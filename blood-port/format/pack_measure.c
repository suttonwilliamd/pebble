//go:build ignore

/* Tiny native launcher: unlike a Python child, the measured child inherits
 * negligible RSS before exec; Linux wait4 reports its peak resident set. */
#define _GNU_SOURCE
#include <sys/wait.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <errno.h>
static double seconds(struct timeval v) { return v.tv_sec+v.tv_usec/1e6; }
int main(int argc,char **argv) {
    if (argc<2) return 1;
    struct timespec start,end;
    struct rusage usage;
    int status;
    if(clock_gettime(CLOCK_MONOTONIC,&start)!=0) return 2;
    pid_t pid=fork();
    if(pid<0) return 2;
    if(pid==0) {
         int f=open("/dev/null",O_WRONLY);
         if(f<0||dup2(f,1)<0||dup2(f,2)<0) _exit(126);
         close(f); execvp(argv[1],argv+1); _exit(127);
    }
    pid_t waited;
    do { waited=wait4(pid,&status,0,&usage); } while(waited<0 && errno==EINTR);
    if(waited!=pid || clock_gettime(CLOCK_MONOTONIC,&end)!=0) return 2;
    if(!WIFEXITED(status)||WEXITSTATUS(status)!=0) return 3;
    double wall=(end.tv_sec-start.tv_sec)+(end.tv_nsec-start.tv_nsec)/1e9;
    printf("{\"wall_s\":%.9f,\"rss_kib\":%ld,\"cpu_s\":%.9f}\n",wall,usage.ru_maxrss,seconds(usage.ru_utime)+seconds(usage.ru_stime));
}
