.text
.global copy_words
copy_words:
    cbz x2, finish
copy_loop:
    ldr w3, [x0], #4
    str w3, [x1], #4
    subs x2, x2, #1
    b.ne copy_loop
finish:
    ret
