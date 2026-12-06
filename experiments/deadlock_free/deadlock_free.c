#include "../lockwrap.h"

pthread_mutex_t a = PTHREAD_MUTEX_INITIALIZER;
pthread_mutex_t b = PTHREAD_MUTEX_INITIALIZER;

void *worker(void *arg) {
    int id = *(int *)arg;
    for (int i = 0; i < 5; i++) {
        tracked_lock(&a, "A");  // same order in both threads
        tracked_lock(&b, "B");
        printf("t%d iteration %d\n", id, i);
        fflush(stdout);
        sleep(1);
        tracked_unlock(&b, "B");
        tracked_unlock(&a, "A");
        usleep(100000);
    }
    return NULL;
}

int main(void) {
    pthread_t x, y;
    int i1 = 1, i2 = 2;
    lock_log_init();
    printf("deadlock_free pid %d\n", getpid());
    fflush(stdout);
    pthread_create(&x, NULL, worker, &i1);
    pthread_create(&y, NULL, worker, &i2);
    pthread_join(x, NULL);
    pthread_join(y, NULL);
    printf("finished\n");
    return 0;
}