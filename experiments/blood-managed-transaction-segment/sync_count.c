#define _GNU_SOURCE
#include <dlfcn.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdio.h>
#include <stdatomic.h>
#include <sys/stat.h>
static _Atomic unsigned long long file_sync,dir_sync,other_sync,failed_sync,fdatasync_calls;
int fsync(int fd) {
    int (*real)(int)=dlsym(RTLD_NEXT,"fsync");
    struct stat st;
    if (fstat(fd,&st)==0) {
        if(S_ISREG(st.st_mode)) file_sync++;
        else if(S_ISDIR(st.st_mode)) dir_sync++;
        else other_sync++;
    } else other_sync++;
    int r=real(fd); if(r<0) failed_sync++;return r;
}
int fdatasync(int fd) {
    int (*real)(int)=dlsym(RTLD_NEXT,"fdatasync"); fdatasync_calls++;
    int r=real(fd); if(r<0) failed_sync++; return r;
}
__attribute__((destructor)) static void result(void){
    const char *p=getenv("SYNC_COUNT_OUTPUT");
    if (!p) return;
    FILE *f=fopen(p,"w"); if(!f)return;
    fprintf(f,"{\"file_fsync\":%llu,\"directory_fsync\":%llu,\"other_fsync\":%llu,\"fdatasync\":%llu,\"failed\":%llu}\n",(unsigned long long)file_sync,(unsigned long long)dir_sync,(unsigned long long)other_sync,(unsigned long long)fdatasync_calls,(unsigned long long)failed_sync);
    fclose(f);
}
