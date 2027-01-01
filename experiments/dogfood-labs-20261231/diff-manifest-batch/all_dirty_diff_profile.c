#define _GNU_SOURCE
#include <dlfcn.h>
#include <sys/stat.h>
#include <stdatomic.h>
#include <errno.h>
#include <unistd.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <fcntl.h>
#include <stdarg.h>
static int (*rfstat)(int,struct stat *),(*rfstatat)(int,const char*,struct stat*,int),(*rlstat)(const char*,struct stat*),(*rstat)(const char*,struct stat*);
static _Atomic uint64_t fs,fsa,ls,st,dircalls,dirbytes,reads,readbytes,preads,preadbytes;
static ssize_t (*rgetdents64)(int,void*,size_t),(*rread)(int,void*,size_t),(*rpread)(int,void*,size_t,off_t),(*rpread64)(int,void*,size_t,off64_t);
enum {LEAF,DIR,DOT,PACK,INDEX,META,OTHER,CLASSES};
static _Atomic uint64_t open_counts[CLASSES],at_counts[CLASSES],statat_counts[CLASSES];
static int (*ropen)(const char*,int,...),(*ropenat)(int,const char*,int,...);
static int bucket(const char*n){if(!n)return OTHER;const char*q=strrchr(n,'/');q=q?q+1:n;size_t z=strlen(q);if(z==8&&q[0]=='f'&&!strcmp(q+5,".py"))return LEAF;if(!strcmp(q,"src")||(z==4&&q[0]=='d'))return DIR;if(!strcmp(q,"."))return DOT;if(z==74&&!strncmp(q,"pack-",5)&&!strcmp(q+69,".pack"))return PACK;if(z==73&&!strncmp(q,"pack-",5)&&!strcmp(q+69,".idx"))return INDEX;if(!strcmp(q,".pebble")||!strcmp(q,"HEAD")||!strcmp(q,"index")||!strcmp(q,"refs")||!strcmp(q,"objects")||!strcmp(q,"format")||!strcmp(q,"pack-catalog")||!strcmp(q,"root"))return META;return OTHER;}
static int mode_needed(int f){return (f&O_CREAT)||((f&O_TMPFILE)==O_TMPFILE);}
int open(const char*n,int f,...){mode_t m=0;if(mode_needed(f)){va_list v;va_start(v,f);m=va_arg(v,int);va_end(v);}int r=ropen(n,f,m),e=errno;atomic_fetch_add(&open_counts[bucket(n)],1);errno=e;return r;}
int openat(int d,const char*n,int f,...){mode_t m=0;if(mode_needed(f)){va_list v;va_start(v,f);m=va_arg(v,int);va_end(v);}int r=ropenat(d,n,f,m),e=errno;atomic_fetch_add(&at_counts[bucket(n)],1);errno=e;return r;}
__attribute__((constructor)) static void init(void){ropen=dlsym(RTLD_NEXT,"open");ropenat=dlsym(RTLD_NEXT,"openat");rfstat=dlsym(RTLD_NEXT,"fstat");rfstatat=dlsym(RTLD_NEXT,"fstatat");rlstat=dlsym(RTLD_NEXT,"lstat");rstat=dlsym(RTLD_NEXT,"stat");rgetdents64=dlsym(RTLD_NEXT,"getdents64");rread=dlsym(RTLD_NEXT,"read");rpread=dlsym(RTLD_NEXT,"pread");rpread64=dlsym(RTLD_NEXT,"pread64");}
int fstat(int fd,struct stat*s){int r=rfstat(fd,s);int e=errno;atomic_fetch_add(&fs,1);errno=e;return r;}
int fstatat(int fd,const char*n,struct stat*s,int flags){int r=rfstatat(fd,n,s,flags);int e=errno;atomic_fetch_add(&fsa,1);atomic_fetch_add(&statat_counts[bucket(n)],1);errno=e;return r;}
int lstat(const char*n,struct stat*s){int r=rlstat(n,s);int e=errno;atomic_fetch_add(&ls,1);errno=e;return r;}
int stat(const char*n,struct stat*s){int r=rstat(n,s);int e=errno;atomic_fetch_add(&st,1);errno=e;return r;}
ssize_t getdents64(int fd,void*buf,size_t n){ssize_t r=rgetdents64(fd,buf,n);int e=errno;atomic_fetch_add(&dircalls,1);if(r>0)atomic_fetch_add(&dirbytes,r);errno=e;return r;}
ssize_t read(int fd,void*buf,size_t n){ssize_t r=rread(fd,buf,n);int e=errno;atomic_fetch_add(&reads,1);if(r>0)atomic_fetch_add(&readbytes,r);errno=e;return r;}
ssize_t pread(int fd,void*buf,size_t n,off_t off){ssize_t r=rpread(fd,buf,n,off);int e=errno;atomic_fetch_add(&preads,1);if(r>0)atomic_fetch_add(&preadbytes,r);errno=e;return r;}
ssize_t pread64(int fd,void*buf,size_t n,off64_t off){ssize_t r=rpread64(fd,buf,n,off);int e=errno;atomic_fetch_add(&preads,1);if(r>0)atomic_fetch_add(&preadbytes,r);errno=e;return r;}
__attribute__((destructor)) static void finish(void){char p[256],b[512];ssize_t n=readlink("/proc/self/exe",p,sizeof(p)-1);if(n<=0||n>=sizeof(p))return;p[n]=0;char*q=p;for(char*c=p;*c;c++)if(*c=='/')q=c+1;
int z=snprintf(b,sizeof(b),"METADATA_IO {\"exe\":\"%s\",\"fstat\":%llu,\"fstatat\":%llu,\"lstat\":%llu,\"stat\":%llu}\n",q,(unsigned long long)fs,(unsigned long long)fsa,(unsigned long long)ls,(unsigned long long)st);
if(z>0&&z<sizeof(b))write(2,b,z);
z=snprintf(b,sizeof(b),"DIFF_IO {\"exe\":\"%s\",\"getdents64\":%llu,\"directory_bytes\":%llu,\"read\":%llu,\"read_bytes\":%llu,\"pread\":%llu,\"pread_bytes\":%llu}\n",q,(unsigned long long)dircalls,(unsigned long long)dirbytes,(unsigned long long)reads,(unsigned long long)readbytes,(unsigned long long)preads,(unsigned long long)preadbytes);if(z>0&&z<sizeof(b))write(2,b,z);
const char*names[]={"leaf","srcdir","dot","pack","idx","metadata","other"};for(int i=0;i<CLASSES;i++){z=snprintf(b,sizeof(b),"PATHCLASS_IO {\"exe\":\"%s\",\"class\":\"%s\",\"open\":%llu,\"openat\":%llu,\"fstatat\":%llu}\n",q,names[i],(unsigned long long)open_counts[i],(unsigned long long)at_counts[i],(unsigned long long)statat_counts[i]);if(z>0&&z<sizeof(b))write(2,b,z);}}
