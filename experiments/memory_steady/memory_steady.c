#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(void) {
    size_t mb = 100;
    char *p = malloc(mb * 1024 * 1024);
    if (!p) {
        perror("malloc");
        return 1;
    }
    memset(p, 1, mb * 1024 * 1024);
    printf("memory_steady pid %d, holding %zu MB\n", getpid(), mb);
    fflush(stdout);
    while (1) {
        sleep(1);
    }
    return 0;
}
