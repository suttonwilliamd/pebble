#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdarg.h>
#include <errno.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static int catalog_fd=-1,armed,paused;
int openat(int fd,const char *p,int flags,...){
 static int (*real)(int,const char*,int,...);if(!real)real=dlsym(RTLD_NEXT,"openat");mode_t mode=0;
 if((flags&O_CREAT)||((flags&O_TMPFILE)==O_TMPFILE)){va_list ap;va_start(ap,flags);mode=va_arg(ap,int);va_end(ap);}
 int q=real(fd,p,flags,mode),e=errno;size_t n=strlen(p);
 if(q>=0&&!strcmp(p,"pack-catalog"))catalog_fd=q;
 if(q>=0&&armed&&!paused&&getenv("PEBBLE_RESIDENT_PAUSE")&&n==74&&!strncmp(p,"pack-",5)&&!strcmp(p+n-5,".pack")){
  paused=1;char x;write(2,"RESIDENT-CHECKPOINT\n",20);if(read(0,&x,1)!=1)_exit(91);
 }
 errno=e;return q;
}
int close(int fd){static int(*real)(int);if(!real)real=dlsym(RTLD_NEXT,"close");if(fd==catalog_fd)catalog_fd=-1;return real(fd);}
int fsync(int fd){static int(*real)(int);if(!real)real=dlsym(RTLD_NEXT,"fsync");int q=real(fd),e=errno;if(q==0&&fd==catalog_fd)armed=1;errno=e;return q;}
