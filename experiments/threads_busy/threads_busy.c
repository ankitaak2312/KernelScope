#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

pthread_mutex_t a = PTHREAD_MUTEX_INITIALIZER;
pthread_mutex_t b = PTHREAD_MUTEX_INITIALIZER;

void *worker(void *arg) {
    volatile unsigned long x = 0;
    while (1) {
        pthread_mutex_lock(&a);  // same order in every thread
        pthread_mutex_lock(&b);
        for (int i = 0; i < 200000; i++) {
            x++;
        }
        pthread_mutex_unlock(&b);
        pthread_mutex_unlock(&a);
        usleep(50000);
    }
    return NULL;
}

int main(void) {
    pthread_t t[4];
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