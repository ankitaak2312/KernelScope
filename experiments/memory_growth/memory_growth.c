#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv) {
    size_t step_mb = argc > 1 ? atoi(argv[1]) : 10;
    size_t max_mb = argc > 2 ? atoi(argv[2]) : 1024;
    size_t total = 0;
    printf("memory_growth pid %d\n", getpid());
    fflush(stdout);
    while (1) {
        if (total < max_mb) {
            char *p = malloc(step_mb * 1024 * 1024);
            if (!p) {
                perror("malloc");
                return 1;
            }
            memset(p, 1, step_mb * 1024 * 1024);  // touch pages so rss grows
            total += step_mb;
            printf("allocated %zu MB\n", total);
            fflush(stdout);
        }
        sleep(1);
    }
    return 0;
}
