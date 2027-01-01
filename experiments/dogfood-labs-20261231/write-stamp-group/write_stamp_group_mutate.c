#define _GNU_SOURCE
#include <dlfcn.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <errno.h>
// Test-only actual parent rename and symlink insertion, scoped to a copied fixture.
static int fired;
static void inject(int fd,const char *name,int rc){
 const char *target=getenv("PEBBLE_STAMP_PARENT"),*match=getenv("PEBBLE_STAMP_LEAF");
 if(fired||rc!=0||!target||!match||!name||strcmp(match,name)!=0)return;
 char link[64],path[4096],backup[4096];snprintf(link,sizeof link,"/proc/self/fd/%d",fd);
 ssize_t n=readlink(link,path,sizeof(path)-1);if(n<0)return;path[n]=0;
 if(strcmp(path,target)!=0)return;
 if(snprintf(backup,sizeof backup,"%s.detached",target)>=(int)sizeof backup)return;
 fired=1;
 if(rename(target,backup)==0){if(symlink(backup,target)!=0)rename(backup,target);}
}
int fstatat(int fd,const char *name,struct stat *s,int flags){
 int(*real)(int,const char*,struct stat*,int)=dlsym(RTLD_NEXT,"fstatat");int rc=real(fd,name,s,flags),e=errno;inject(fd,name,rc);errno=e;return rc;
}
int fstatat64(int fd,const char *name,struct stat64 *s,int flags){
 int(*real)(int,const char*,struct stat64*,int)=dlsym(RTLD_NEXT,"fstatat64");int rc=real(fd,name,s,flags),e=errno;inject(fd,name,rc);errno=e;return rc;
}
