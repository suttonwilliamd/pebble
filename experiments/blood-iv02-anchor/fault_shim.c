#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
/* Test-only synthetic race/error injection; never changes actual app code. */
int renameat2(int from,const char *src,int to,const char *dest,unsigned flags){
 static int(*real)(int,const char*,int,const char*,unsigned);
 if(!real)real=dlsym(RTLD_NEXT,"renameat2");
 if(getenv("IV02_COLLIDE")&&!strncmp(src,"draft-",6)&&!strncmp(dest,"event-",6)){
  int f=openat(to,dest,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
  if(f>=0){static const char data[]="foreign contender\n";write(f,data,sizeof(data)-1);fsync(f);close(f);}
 }
 const char *io=getenv("IV02_RENAME_ERROR");
 if(io&&!strcmp(io,"before")){errno=EIO;return -1;}
 int result=real(from,src,to,dest,flags);
 if(result==0&&io&&!strcmp(io,"after")){errno=EIO;return -1;}
 return result;
}
int fsync(int fd){
 static int(*real)(int);static int injected;
 if(!real)real=dlsym(RTLD_NEXT,"fsync");
 const char *mode=getenv("IV02_SYNC_ERROR");struct stat st;
 if(mode&&!injected&&fstat(fd,&st)==0&&((!strcmp(mode,"file")&&S_ISREG(st.st_mode))||(!strcmp(mode,"dir")&&S_ISDIR(st.st_mode)))){
  injected=1;errno=EIO;return -1;
 }
 return real(fd);
}
