// Example AArch64-style source for static analysis (illustrative only).
.text
.global vector_sum
vector_sum:
    mov x2, #0              // index
    mov x3, #0              // accumulator
    cmp x1, #0
    b.eq done
loop:
    ldr w4, [x0, x2, lsl #2]
    add x3, x3, x4
    add x2, x2, #1
    cmp x2, x1
    b.lt loop
done:
    mov x0, x3
    ret
