#include "../lockwrap.h"

pthread_mutex_t a = PTHREAD_MUTEX_INITIALIZER;
pthread_mutex_t b = PTHREAD_MUTEX_INITIALIZER;

void *worker(void *arg) {
    volatile unsigned long x = 0;
    while (1) {
        tracked_lock(&a, "A");  // same order in every thread
        tracked_lock(&b, "B");
        for (int i = 0; i < 200000; i++) {
            x++;
        }
        tracked_unlock(&b, "B");
        tracked_unlock(&a, "A");
        usleep(200000);
    }
    return NULL;
}

int main(void) {
    pthread_t t[4];
    lock_log_init();
    printf("threads_busy pid %d\n", getpid());
    fflush(stdout);
    for (int i = 0; i < 4; i++) {
        pthread_create(&t[i], NULL, worker, NULL);
    }
    for (int i = 0; i < 4; i++) {
        pthread_join(t[i], NULL);
    }
    return 0;
}