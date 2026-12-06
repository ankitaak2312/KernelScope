CATEGORIES = {
    "file_io": [
        "open", "openat", "openat2", "creat", "close", "read", "write", "pread64",
        "pwrite64", "readv", "writev", "lseek", "stat", "fstat", "lstat",
        "newfstatat", "statx", "access", "faccessat", "faccessat2", "getdents",
        "getdents64", "unlink", "unlinkat", "mkdir", "mkdirat", "rmdir", "rename",
        "renameat", "renameat2", "readlink", "readlinkat", "chmod", "fchmod",
        "chown", "fchown", "truncate", "ftruncate", "fsync", "fdatasync", "dup",
        "dup2", "dup3", "fcntl", "ioctl", "getcwd", "chdir", "sendfile",
        "copy_file_range", "statfs", "fstatfs", "flock", "utimensat",
    ],
    "network": [
        "socket", "connect", "accept", "accept4", "bind", "listen", "sendto",
        "recvfrom", "sendmsg", "recvmsg", "sendmmsg", "recvmmsg", "shutdown",
        "getsockname", "getpeername", "getsockopt", "setsockopt", "socketpair",
        "poll", "ppoll", "select", "pselect6", "epoll_create", "epoll_create1",
        "epoll_ctl", "epoll_wait", "epoll_pwait",
    ],
    "process": [
        "clone", "clone3", "fork", "vfork", "execve", "execveat", "wait4",
        "waitid", "exit", "exit_group", "kill", "tkill", "tgkill", "getpid",
        "getppid", "gettid", "setsid", "setpgid", "getuid", "geteuid", "getgid",
        "getegid", "prctl", "arch_prctl", "set_tid_address", "set_robust_list",
        "rseq", "sched_yield", "sched_getaffinity", "sched_setaffinity",
        "rt_sigaction", "rt_sigprocmask", "rt_sigreturn", "sigaltstack",
        "prlimit64", "getrlimit", "setrlimit", "nanosleep", "clock_nanosleep",
        "clock_gettime", "gettimeofday", "getrandom", "uname",
    ],
    "memory": [
        "mmap", "munmap", "mprotect", "mremap", "brk", "madvise", "mlock",
        "munlock", "msync", "mincore", "membarrier",
    ],
    "ipc_sync": [
        "futex", "pipe", "pipe2", "eventfd", "eventfd2", "shmget", "shmat",
        "shmdt", "shmctl", "msgget", "msgsnd", "msgrcv", "msgctl", "semget",
        "semop", "semctl", "semtimedop", "mq_open", "mq_send", "mq_receive",
    ],
}

NAME_TO_CATEGORY = {n: cat for cat, names in CATEGORIES.items() for n in names}


def categorize(name):
    return NAME_TO_CATEGORY.get(name, "other")