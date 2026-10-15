#define N 256
static volatile int buf[N];

int main(void)
{
    int sum = 0;
    for (int rep = 0; rep < 8; rep++)
        for (int i = 0; i < N; i++) {
            buf[i] = i + rep;
            __sync_synchronize();
            sum += buf[(i * 7) % N];
        }
    // Every slot holds the value written in this repetition by the time it is read
    // only when (i * 7) % N <= i; compare with a plain recomputation instead.
    int ref = 0;
    for (int rep = 0; rep < 8; rep++)
        for (int i = 0; i < N; i++) {
            int j = (i * 7) % N;
            ref += j <= i ? j + rep : (rep ? j + rep - 1 : 0);
        }
    return sum == ref ? 0 : 1;
}
