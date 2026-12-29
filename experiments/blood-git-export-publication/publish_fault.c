#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <sys/stat.h>
#include <dirent.h>
#include <unistd.h>
#include <signal.h>
/* Synthetic test-only observation and error injection. */
static int published, failed, paused;static unsigned packed_reads;
static int draft_exists(const char *parent){
 if(!parent)return 0;DIR *d=opendir(parent);if(!d)return 0;struct dirent* e;int yes=0;
 while((e=readdir(d)))if(!strncmp(e->d_name,".pebble-export-",15)){yes=1;break;}
 closedir(d);return yes;
}
int openat(int fd,const char *p,int flags,...){
 static int (*real)(int,const char*,int,...);if(!real)real=dlsym(RTLD_NEXT,"openat");
 mode_t m=0;if((flags&O_CREAT)||((flags&O_TMPFILE)==O_TMPFILE)){va_list v;va_start(v,flags);m=va_arg(v,int);va_end(v);}
 int r=real(fd,p,flags,m),e=errno;const char *mode=getenv("PUB_PAUSE");
 if(r>=0&&!paused&&mode){
  int yes=(!strcmp(mode,"source")&&!strcmp(p,"worktree.guard")&&draft_exists(getenv("PUB_PARENT")));
  if(!strcmp(mode,"stage")&&!strcmp(p,"packed-refs")&&!(flags&O_CREAT)&&++packed_reads==2)yes=1;
  if(yes){paused=1;char c;write(2,"PUBLISH-PAUSED\n",15);if(read(0,&c,1)!=1)_exit(88);}
 }
 errno=e;return r;
}
int renameat2(int from,const char *src,int to,const char *dst,unsigned flags){
 static int (*real)(int,const char*,int,const char*,unsigned);if(!real)real=dlsym(RTLD_NEXT,"renameat2");
 const char *mode=getenv("PUB_FAULT");
 if(!strncmp(src,".pebble-export-",15)&&mode){
  if(!strcmp(mode,"contender")){if(mkdirat(to,dst,0700)==0){int d=openat(to,dst,O_DIRECTORY|O_RDONLY);int f=openat(d,"foreign",O_CREAT|O_EXCL|O_WRONLY,0600);if(f>=0){write(f,"foreign\n",8);close(f);}close(d);}}
  if(!strcmp(mode,"kill-before"))kill(getpid(),SIGKILL);
  if(!strcmp(mode,"before-rename")){errno=EIO;return -1;}
 }
 int r=real(from,src,to,dst,flags);
 if(r==0&&!strncmp(src,".pebble-export-",15)){published=1;if(mode&&!strcmp(mode,"kill-after"))kill(getpid(),SIGKILL);if(mode&&!strcmp(mode,"after-rename")){errno=EIO;return -1;}}
 return r;
}
int fsync(int fd){
 static int(*real)(int);if(!real)real=dlsym(RTLD_NEXT,"fsync");const char*mode=getenv("PUB_FAULT");struct stat st;
 if(!failed&&mode&&((!strcmp(mode,"file-sync")&&fstat(fd,&st)==0&&S_ISREG(st.st_mode))||(!strcmp(mode,"post-visible-sync")&&published))){failed=1;errno=EIO;return -1;}
 return real(fd);
}
