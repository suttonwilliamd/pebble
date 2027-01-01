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
