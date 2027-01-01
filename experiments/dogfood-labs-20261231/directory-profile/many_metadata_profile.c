#define _GNU_SOURCE
#include <dlfcn.h>
#include <sys/stat.h>
#include <stdatomic.h>
#include <errno.h>
#include <unistd.h>
#include <stdio.h>
#include <stdint.h>
static int (*rfstat)(int,struct stat *),(*rfstatat)(int,const char*,struct stat*,int),(*rlstat)(const char*,struct stat*),(*rstat)(const char*,struct stat*);
static _Atomic uint64_t fs,fsa,ls,st;
__attribute__((constructor)) static void init(void){rfstat=dlsym(RTLD_NEXT,"fstat");rfstatat=dlsym(RTLD_NEXT,"fstatat");rlstat=dlsym(RTLD_NEXT,"lstat");rstat=dlsym(RTLD_NEXT,"stat");}
int fstat(int fd,struct stat*s){int r=rfstat(fd,s);int e=errno;atomic_fetch_add(&fs,1);errno=e;return r;}
int fstatat(int fd,const char*n,struct stat*s,int flags){int r=rfstatat(fd,n,s,flags);int e=errno;atomic_fetch_add(&fsa,1);errno=e;return r;}
int lstat(const char*n,struct stat*s){int r=rlstat(n,s);int e=errno;atomic_fetch_add(&ls,1);errno=e;return r;}
int stat(const char*n,struct stat*s){int r=rstat(n,s);int e=errno;atomic_fetch_add(&st,1);errno=e;return r;}
__attribute__((destructor)) static void finish(void){char p[256],b[512];ssize_t n=readlink("/proc/self/exe",p,sizeof(p)-1);if(n<=0||n>=sizeof(p))return;p[n]=0;char*q=p;for(char*c=p;*c;c++)if(*c=='/')q=c+1;
int z=snprintf(b,sizeof(b),"METADATA_IO {\"exe\":\"%s\",\"fstat\":%llu,\"fstatat\":%llu,\"lstat\":%llu,\"stat\":%llu}\n",q,(unsigned long long)fs,(unsigned long long)fsa,(unsigned long long)ls,(unsigned long long)st);
if(z>0&&z<sizeof(b))write(2,b,z);}
