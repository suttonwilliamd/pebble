#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <errno.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

/* Diagnostic interposition only: real libc operations, arguments, return
   values and errno preserved. No tracing of file contents or absolute paths.
   Direct syscalls / hidden libc calls aren't captured; counts are a lower bound. */
enum category {OTHER,DIR,PACK,PACK_INDEX,CATALOG,LOOSE,REF,META,GUARD,WORK,INTENT,TEMP,BATCH,STDIO,NC};
static const char *cats[]={"other","directory","pack_data","pack_index","pack_catalog","loose_object","ref","metadata","guard","working_file","intent_bundle","temporary","batch","stdio"};
enum operation {OPEN,OPENAT,READ,PREAD,WRITE,PWRITE,FSTAT,FSTATAT,FSYNC,CLOSE,RENAME,FLOCK,READLINKAT,NO};
static const char *ops[]={"open","openat","read","pread","write","pwrite","fstat","fstatat","fsync","close","renameat2","flock","readlinkat"};
struct statline { uint64_t calls, bytes, ns, errors; };
static struct statline totals[NO][NC];
#define FD_MAX 65536
static unsigned char types[FD_MAX];

static int (*r_open)(const char*,int,...);
static int (*r_openat)(int,const char*,int,...);
static ssize_t (*r_read)(int,void*,size_t);
static ssize_t (*r_pread)(int,void*,size_t,off_t);
static ssize_t (*r_write)(int,const void*,size_t);
static ssize_t (*r_pwrite)(int,const void*,size_t,off_t);
static int (*r_fstat)(int,struct stat*);
static int (*r_fstatat)(int,const char*,struct stat*,int);
static int (*r_fsync)(int);
static int (*r_close)(int);
static int (*r_renameat2)(int,const char*,int,const char*,unsigned);
static int (*r_flock)(int,int);
static ssize_t (*r_readlinkat)(int,const char*,char*,size_t);

static inline uint64_t now(void) {
 struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t);
 return (uint64_t)t.tv_sec*1000000000ULL+t.tv_nsec;
}
static inline int fdclass(int fd) {
 if (fd>=0 && fd<=2) return STDIO;
 if (fd>=0 && fd<FD_MAX) return __atomic_load_n(&types[fd],__ATOMIC_RELAXED);
 return OTHER;
}
static bool ends(const char *s,const char *tail){
 size_t a=strlen(s),b=strlen(tail);
 return a>=b&&!memcmp(s+a-b,tail,b);
}
static int classify(const char *path,int flags){
 if (flags&O_DIRECTORY) {
   if ((flags&O_TMPFILE)==O_TMPFILE) return TEMP;
   return DIR;
 }
 if (!path) return OTHER;
 const char *s=strrchr(path,'/'); s=s?s+1:path;
 if (!strcmp(s,"pack-catalog")) return CATALOG;
 if (!strncmp(s,"pack-",5)&&ends(s,".pack")) return PACK;
 if (!strncmp(s,"pack-",5)&&ends(s,".idx")) return PACK_INDEX;
 if (ends(s,".obj")) return LOOSE;
 if (ends(s,".ref")) return REF;
 if (!strcmp(s,"format")||!strcmp(s,"HEAD")||!strcmp(s,"index")) return META;
 if (ends(s,".guard")||ends(s,".lock")) return GUARD;
 if (!strcmp(s,"intent.bin")) return INTENT;
 if (ends(s,".batch")) return BATCH;
 if (!strncmp(s,".pebble-tmp-",12)) return TEMP;
 if (ends(s,".bin")||ends(s,".py")||!strcmp(s,".pebbleignore")) return WORK;
 return OTHER;
}
static inline void remember(int fd,int category){
 if(fd>=3&&fd<FD_MAX)__atomic_store_n(&types[fd],category,__ATOMIC_RELAXED);
}
static inline void add(int op,int cat,uint64_t elapsed,int64_t retval,bool has_bytes){
 struct statline *s=&totals[op][cat];
 __atomic_fetch_add(&s->calls,1,__ATOMIC_RELAXED);
 __atomic_fetch_add(&s->ns,elapsed,__ATOMIC_RELAXED);
 if(retval<0)__atomic_fetch_add(&s->errors,1,__ATOMIC_RELAXED);
 if(has_bytes&&retval>0)__atomic_fetch_add(&s->bytes,(uint64_t)retval,__ATOMIC_RELAXED);
}
__attribute__((constructor)) static void initialize(void){
#define GET(name) r_##name=dlsym(RTLD_NEXT,#name)
 GET(open);GET(openat);GET(read);GET(pread);GET(write);GET(pwrite);
 GET(fstat);GET(fstatat);GET(fsync);GET(close);GET(renameat2);GET(flock);GET(readlinkat);
#undef GET
}
int open(const char *p,int flags,...){
 mode_t mode=0; if((flags&O_CREAT)||((flags&O_TMPFILE)==O_TMPFILE)){va_list ap;va_start(ap,flags);mode=va_arg(ap,int);va_end(ap);}
 int c=classify(p,flags);
 uint64_t t=now();int q=r_open?r_open(p,flags,mode):syscall(SYS_openat,AT_FDCWD,p,flags,mode);int e=errno;uint64_t d=now()-t;
 remember(q,c);add(OPEN,c,d,q,false);errno=e;return q;
}
int openat(int fd,const char *p,int flags,...){
 mode_t mode=0; if((flags&O_CREAT)||((flags&O_TMPFILE)==O_TMPFILE)){va_list ap;va_start(ap,flags);mode=va_arg(ap,int);va_end(ap);}
 int c=classify(p,flags);
 uint64_t t=now();int q=r_openat?r_openat(fd,p,flags,mode):syscall(SYS_openat,fd,p,flags,mode);int e=errno;uint64_t d=now()-t;
 remember(q,c);add(OPENAT,c,d,q,false);errno=e;return q;
}
#define FDOP(ret,name,op,nbytes,params,realargs,sysargs) \
ret name params {int c=fdclass(fd);uint64_t t=now();ret q=r_##name?r_##name realargs:syscall sysargs;int e=errno;uint64_t d=now()-t;add(op,c,d,q,nbytes);errno=e;return q;}
FDOP(ssize_t,read,READ,true,(int fd,void *b,size_t n),(fd,b,n),(SYS_read,fd,b,n))
FDOP(ssize_t,pread,PREAD,true,(int fd,void *b,size_t n,off_t off),(fd,b,n,off),(SYS_pread64,fd,b,n,off))
FDOP(ssize_t,write,WRITE,true,(int fd,const void *b,size_t n),(fd,b,n),(SYS_write,fd,b,n))
FDOP(ssize_t,pwrite,PWRITE,true,(int fd,const void *b,size_t n,off_t off),(fd,b,n,off),(SYS_pwrite64,fd,b,n,off))
FDOP(int,fstat,FSTAT,false,(int fd,struct stat *s),(fd,s),(SYS_fstat,fd,s))
FDOP(int,fsync,FSYNC,false,(int fd),(fd),(SYS_fsync,fd))
FDOP(int,flock,FLOCK,false,(int fd,int op),(fd,op),(SYS_flock,fd,op))
int close(int fd){int c=fdclass(fd);uint64_t t=now();int q=r_close?r_close(fd):syscall(SYS_close,fd);int e=errno;uint64_t d=now()-t;remember(fd,OTHER);add(CLOSE,c,d,q,false);errno=e;return q;}
int fstatat(int fd,const char *p,struct stat *s,int flags){
 int c=classify(p,0);uint64_t t=now();int q=r_fstatat?r_fstatat(fd,p,s,flags):syscall(SYS_newfstatat,fd,p,s,flags);int e=errno;uint64_t d=now()-t;
 add(FSTATAT,c,d,q,false);errno=e;return q;
}
int renameat2(int fd,const char *from,int td,const char *to,unsigned flags){
 int c=classify(to,0);uint64_t t=now();int q=r_renameat2?r_renameat2(fd,from,td,to,flags):syscall(SYS_renameat2,fd,from,td,to,flags);int e=errno;uint64_t d=now()-t;
 add(RENAME,c,d,q,false);errno=e;return q;
}
ssize_t readlinkat(int fd,const char *p,char *b,size_t n){
 int c=classify(p,0);uint64_t t=now();ssize_t q=r_readlinkat?r_readlinkat(fd,p,b,n):syscall(SYS_readlinkat,fd,p,b,n);int e=errno;uint64_t d=now()-t;
 add(READLINKAT,c,d,q,true);errno=e;return q;
}
__attribute__((destructor)) static void dump(void){
 const char *p=getenv("PEBBLE_IO_PROFILE");
 if(!p)return;
 int fd=syscall(SYS_openat,AT_FDCWD,p,O_CREAT|O_WRONLY|O_TRUNC|O_CLOEXEC,0600);
 if(fd<0)return;
 char buf[65536];size_t n=0;bool first=true;
 n+=snprintf(buf+n,sizeof(buf)-n,"{\n");
 for(int o=0;o<NO;o++)for(int c=0;c<NC;c++){
  struct statline s=totals[o][c];if(!s.calls)continue;
  n+=snprintf(buf+n,sizeof(buf)-n,"%s  \"%s/%s\": {\"calls\":%llu,\"bytes\":%llu,\"ns\":%llu,\"errors\":%llu}",first?"":",\n",ops[o],cats[c],(unsigned long long)s.calls,(unsigned long long)s.bytes,(unsigned long long)s.ns,(unsigned long long)s.errors);
  first=false;
 }
 n+=snprintf(buf+n,sizeof(buf)-n,"\n}\n");
 if(n<sizeof(buf))syscall(SYS_write,fd,buf,n);
 syscall(SYS_close,fd);
}
