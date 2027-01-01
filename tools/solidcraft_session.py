"""Hand a verified preview to the running desktop via SolidCraft's Python API."""

from pathlib import Path
import socket

from tools.solidcraft_cli import solidcraft_cli


def show(session, model, older, expected_links):
    def call(name, **params):
        return session.call_command(id=name, params=params)

    def tabs():
        return call("document.list")["documents"]

    def path(tab):
        return Path(tab["path"]) if tab.get("path") else None

    def activate(tab):
        if not tab["active"]:
            call("document.activate", document_id=tab["document_id"])

    def current():
        tab = next((t for t in tabs() if t["active"]), None)
        if not tab or path(tab) != model or tab["dirty"]:
            raise ValueError("Expected a clean, active preview. Preserved open tabs.")
        return tab["document_id"]

    existing = next((t for t in tabs() if path(t) == model), None)
    if existing:
        activate(existing)
    else:
        call("doc.open", path=str(model), new_tab=True)
    target = current()
    links = session.call_command(id="component.links", document=target)["links"]
    if len(links) != expected_links or any(
        not link["found"] or not Path(link["file"]).resolve().is_relative_to(model.parent.parent)
        for link in links
    ):
        raise ValueError("Unexpected linked sources. Preserved open tabs.")
    changed = [link["component"] for link in links if link["changed"]]
    if changed:
        session.call_command(
            id="component.update_links", document=current(), params={"components": changed}
        )
        raise ValueError("Refreshed changed links in memory. Reverify before retiring the old preview.")
    for tab in tabs():
        if path(tab) in older and path(tab) != model and not tab["dirty"]:
            activate(tab)
            call("document.close", document_id=tab["document_id"], discard=False)
    activate(next(t for t in tabs() if t["document_id"] == target))
    current()
    print(f"Live preview: {model} ({len(links)} links current)")
    return {path(t) for t in tabs() if path(t)}


def handoff(model, older, expected_links):
    import solidcraft as sc

    with socket.create_connection(("127.0.0.1", 27878), timeout=1):
        pass
    # SolidCraft redacts tab paths outside allowed folders, hiding the old preview.
    allowed = [str(model.parent.parent)]
    allowed.extend(str(p.parent) for p in sorted(older) if p.parent.is_dir()
                   and p.parent.resolve() == p.parent)
    with sc.connect(
        "127.0.0.1:27878", cli=solidcraft_cli(), allow_paths=allowed
    ) as session:
        return show(session, model, older, expected_links)
