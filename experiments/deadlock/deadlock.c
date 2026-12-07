#include "../lockwrap.h"

pthread_mutex_t a = PTHREAD_MUTEX_INITIALIZER;
pthread_mutex_t b = PTHREAD_MUTEX_INITIALIZER;

void *t1(void *arg) {
    tracked_lock(&a, "A");
    printf("t1 has A\n");
    fflush(stdout);
    sleep(1);
    tracked_lock(&b, "B");  // waits for B, held by t2
    printf("t1 has both\n");
    tracked_unlock(&b, "B");
    tracked_unlock(&a, "A");
    return NULL;
}

void *t2(void *arg) {
    tracked_lock(&b, "B");
    printf("t2 has B\n");
    fflush(stdout);
    sleep(1);
    tracked_lock(&a, "A");  // waits for A, held by t1
    printf("t2 has both\n");
    tracked_unlock(&a, "A");
    tracked_unlock(&b, "B");
    return NULL;
}

int main(int argc, char **argv) {
    pthread_t x, y;
    lock_log_init();
    printf("deadlock pid %d\n", getpid());
    fflush(stdout);
    if (argc > 1) {
        sleep(atoi(argv[1]));  // lets you start watching before it deadlocks
    }
    pthread_create(&x, NULL, t1, NULL);
    pthread_create(&y, NULL, t2, NULL);
    pthread_join(x, NULL);
    pthread_join(y, NULL);
    printf("finished\n");
    return 0;
}