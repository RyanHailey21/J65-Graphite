#pragma once
#include <dirent.h>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <sys/stat.h>

// Publish one complete JSON line with a rename. Never rotate away a physical
// result. A power failure before rename can only leave an unpublished .tmp.
namespace stage4 {
struct ResultStore {
  const char *root;
  bool append(const char *id, const char *json, size_t bytes) const {
    char path[96], tmp[100];
    if (!bytes || bytes>65535 || !*id || strlen(id)>32 ||
        strspn(id,"0123456789abcdef-")!=strlen(id)) return false;
    if (snprintf(path,sizeof path,"%s/%s.jsonl",root,id)>=int(sizeof path)) return false;
    snprintf(tmp,sizeof tmp,"%s.tmp",path);
    struct stat st;
    if (stat(path,&st)==0 || errno!=ENOENT) return false;
    FILE *out=fopen(tmp,"wb");
    if (!out) return false;
    const bool wrote=fwrite(json,1,bytes,out)==bytes && fputc('\n',out)!=EOF && fflush(out)==0;
    const bool closed=fclose(out)==0;
    if (wrote && closed && rename(tmp,path)==0) return true;
    remove(tmp);
    return false;
  }
  template<class Send> bool stream(Send send) const {
    DIR *dir=opendir(root);
    if (!dir) return false;
    bool ok=true;
    while (ok) {
      errno=0;
      auto *entry=readdir(dir);
      if (!entry) { ok=errno==0; break; }
      const char *name=entry->d_name;
      const size_t n=strspn(name,"0123456789abcdef-");
      if (!n || n>32 || strcmp(name+n,".jsonl")) continue;
      char path[96], chunk[1024];
      if (snprintf(path,sizeof path,"%s/%s",root,name)>=int(sizeof path)) { ok=false; break; }
      FILE *in=fopen(path,"rb");
      if (!in) { ok=false; break; }
      while (size_t len=fread(chunk,1,sizeof chunk,in)) {
        if (!send(chunk,len)) { ok=false; break; }
      }
      if (ferror(in)) ok=false;
      fclose(in);
    }
    closedir(dir);
    return ok;
  }
};
}
