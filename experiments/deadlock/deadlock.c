#include <pthread.h>
#include <stdio.h>
#include <unistd.h>

pthread_mutex_t a = PTHREAD_MUTEX_INITIALIZER;
pthread_mutex_t b = PTHREAD_MUTEX_INITIALIZER;

void *t1(void *arg) {
    pthread_mutex_lock(&a);
    printf("t1 has A\n");
    fflush(stdout);
    sleep(1);
    pthread_mutex_lock(&b);  // waits for B, held by t2
    printf("t1 has both\n");
    pthread_mutex_unlock(&b);
    pthread_mutex_unlock(&a);
    return NULL;
}

void *t2(void *arg) {
    pthread_mutex_lock(&b);
    printf("t2 has B\n");
    fflush(stdout);
    sleep(1);
    pthread_mutex_lock(&a);  // waits for A, held by t1
    printf("t2 has both\n");
    pthread_mutex_unlock(&a);
    pthread_mutex_unlock(&b);
    return NULL;
}

int main(void) {
    pthread_t x, y;
    printf("deadlock pid %d\n", getpid());
    fflush(stdout);
    pthread_create(&x, NULL, t1, NULL);
    pthread_create(&y, NULL, t2, NULL);
    pthread_join(x, NULL);
    pthread_join(y, NULL);
    printf("finished\n");
    return 0;
}
