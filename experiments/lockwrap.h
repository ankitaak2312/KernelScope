#ifndef LOCKWRAP_H
#define LOCKWRAP_H
#define _GNU_SOURCE
#include <fcntl.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

// logs lock events when KS_LOCKLOG=<file> is set, does nothing otherwise
static int lock_log_fd = -1;

static void lock_log_init(void) {
    const char *path = getenv("KS_LOCKLOG");
    if (path) {
        lock_log_fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0644);
    }
}

static void lock_log(const char *event, const char *name) {
    if (lock_log_fd < 0) return;
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    char buf[128];
    int n = snprintf(buf, sizeof buf, "%ld.%06ld %ld %s %s\n", (long)ts.tv_sec,
                     ts.tv_nsec / 1000, (long)syscall(SYS_gettid), event, name);
    (void)!write(lock_log_fd, buf, n);
}

static void tracked_lock(pthread_mutex_t *m, const char *name) {
    lock_log("wait", name);
    pthread_mutex_lock(m);
    lock_log("acquire", name);
}

static void tracked_unlock(pthread_mutex_t *m, const char *name) {
    lock_log("release", name);  // log first so the order in the file is right
    pthread_mutex_unlock(m);
}
#endif