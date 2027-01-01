#define _GNU_SOURCE
#include <sys/stat.h>
#include <fcntl.h>
#include <dlfcn.h>
#include <unistd.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
static int fired;
static void mutate(int fd,const char *name,int rc){
    const char *match=getenv("PEBBLE_DIFF_LAB_MUTATE");
    if(!fired && rc==0 && match && name && strcmp(match,name)==0){
        fired=1;
        int out=openat(fd,"F0000.PY",O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600);
        if(out>=0){write(out,"test-owned alias\n",17);close(out);}
    }
}
int fstatat(int fd,const char *name,struct stat *s,int flags){
    int (*real)(int,const char*,struct stat*,int)=dlsym(RTLD_NEXT,"fstatat");int rc=real(fd,name,s,flags),e=errno;mutate(fd,name,rc);errno=e;return rc;
}
int fstatat64(int fd,const char *name,struct stat64 *s,int flags){
    int (*real)(int,const char*,struct stat64*,int)=dlsym(RTLD_NEXT,"fstatat64");int rc=real(fd,name,s,flags),e=errno;mutate(fd,name,rc);errno=e;return rc;
}
#include <stdarg.h>
static int opens;
static void mutate_open(int fd,const char *name,int rc){
 const char *match=getenv("PEBBLE_DIFF_LAB_OPEN_MUTATE");
 const char *count=getenv("PEBBLE_DIFF_LAB_OPEN_COUNT");int threshold=count?atoi(count):2;
 if(rc>=0 && match && name && strcmp(match,name)==0 && ++opens==threshold && !fired){
  fired=1;int (*real)(int,const char*,int,...)=dlsym(RTLD_NEXT,"openat");
  const char *alias=getenv("PEBBLE_DIFF_LAB_ALIAS");if(!alias)alias="F0000.PY";
  int out=real(fd,alias,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600);
  if(out>=0){write(out,"test-owned alias\n",17);close(out);}
 }
}
#define OPEN_WRAPPER(sym) int sym(int fd,const char *name,int flags,...){ \
 int (*real)(int,const char*,int,...)=dlsym(RTLD_NEXT,#sym); \
 mode_t m=0; if(flags&O_CREAT || (flags&O_TMPFILE)==O_TMPFILE){va_list a;va_start(a,flags);m=va_arg(a,int);va_end(a);} \
 int rc=real(fd,name,flags,m),e=errno;mutate_open(fd,name,rc);errno=e;return rc;}
OPEN_WRAPPER(openat)
OPEN_WRAPPER(openat64)
#include <stdio.h>
static int pack_fired;
static void mutate_pack(int fd,void *buf,ssize_t got,off64_t off){
 const char *target=getenv("PEBBLE_PACK_MUTATE"),*byte=getenv("PEBBLE_PACK_MUTATE_OFFSET");
 if(pack_fired||!target||!byte||got<=0||off<0)return;
 off64_t pos=strtoll(byte,NULL,10);
 if(pos<off||pos-off>=got)return;
 char link[64],path[4096];snprintf(link,sizeof link,"/proc/self/fd/%d",fd);
 ssize_t n=readlink(link,path,sizeof(path)-1);if(n<0)return;path[n]=0;
 if(strcmp(path,target)!=0)return;
 int (*real)(const char*,int,...)=dlsym(RTLD_NEXT,"open");
 int out=real(target,O_WRONLY|O_NOFOLLOW|O_CLOEXEC);if(out<0)return;
 unsigned char v=((unsigned char *)buf)[pos-off]^0x01;
 if(pwrite(out,&v,1,pos)==1)pack_fired=1;close(out);
}
ssize_t pread(int fd,void *buf,size_t n,off_t off){
 ssize_t (*real)(int,void*,size_t,off_t)=dlsym(RTLD_NEXT,"pread");ssize_t r=real(fd,buf,n,off);int e=errno;mutate_pack(fd,buf,r,off);errno=e;return r;
}
ssize_t pread64(int fd,void *buf,size_t n,off64_t off){
 ssize_t (*real)(int,void*,size_t,off64_t)=dlsym(RTLD_NEXT,"pread64");ssize_t r=real(fd,buf,n,off);int e=errno;mutate_pack(fd,buf,r,off);errno=e;return r;
}
