// Prints the identity words a sketch builds into its sync block, without running it.
// Compile with -DSKETCH_INO='"/path/to/sketch.ino"'.
#include <stdio.h>
#include SKETCH_INO

int main() {
    printf("fw_version=%u fw_flags=%u\n", (unsigned)lbBlock.fw_version, (unsigned)lbBlock.fw_flags);
    return 0;
}
