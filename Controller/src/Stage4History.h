#pragma once
#include <dirent.h>
#include <cerrno>
#include <cstdio>
#include <cstring>
#include <sys/stat.h>

// Publish one complete JSON line with a rename. Only explicit, verified
// acknowledgements may retire records. Ignore incomplete .tmp files.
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
  static constexpr unsigned keep=20;
  // Recover order across boots without a counter write to flash. Legacy
  // records have no sequence and are ordered by bench receipts on the PC.
  template<class Visit> bool visit(Visit fn) const {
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
      ok=fn(in,chunk,sizeof chunk) && !ferror(in);
      fclose(in);
    }
    closedir(dir);
    return ok;
  }
  bool inventory(unsigned &count,unsigned &last) const {
    count=last=0;
    return visit([&](FILE *in,char *chunk,size_t) {
      if (!fgets(chunk,64,in)) return false;
      unsigned seq=0;
      if (sscanf(chunk,"{\"history_seq\":%u",&seq)==1 && seq>last) last=seq;
      ++count;
      return true;
    });
  }
  template<class Send> bool stream(Send send) const {
    return visit([&](FILE *in,char *chunk,size_t size) {
      while (size_t len=fread(chunk,1,size,in)) {
        if (!send(chunk,len)) return false;
      }
      return true;
    });
  }
  template<class Matches> bool retire(const char *id,unsigned count,Matches matches) const {
    if (count<=keep || strlen(id)!=27 || id[16]!='-' ||
        strspn(id,"0123456789abcdef")!=16 || strspn(id+17,"0123456789")!=10) return false;
    char path[96];
    if (snprintf(path,sizeof path,"%s/%s.jsonl",root,id)>=int(sizeof path)) return false;
    FILE *in=fopen(path,"rb");
    if (!in) return false;
    const bool ok=matches(in) && feof(in) && !ferror(in);
    return fclose(in)==0 && ok && remove(path)==0;
  }
};
}
