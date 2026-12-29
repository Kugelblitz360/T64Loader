; Byte 3 is patched by the VICE runner with the configured file-table limit.
*=$1000
    jmp start
limit: !byte 10
start:
    sei
    cld
    lda limit
    asl
    asl
    tax
    lda #$a5
-   sta $0391,x
    inx
    cpx #111
    bne -
again:
    lda #1
    ldx #<filename
    ldy #>filename
    jsr $ffbd
    lda $98
    tay
    clc
    adc #1
    ldx #8
    jsr $ffba
    jsr $ffc0
    bcs full
    lda $98
    sta $3000
    cmp limit
    bcc again
    beq again
    bcs done
full:
    sta $3001
    lda $98
    sta $3002
    ldx limit
    jsr $ffc6
    jsr $ffcf
    sta $3003
    jsr $ffcc
    ldx limit
    jsr $ffc6
    jsr $ffcf
    sta $3004
    jsr $ffcc
    jsr $ffe7
    lda $98
    sta $3005
    lda #$5a
    sta $3006
done:
    jmp $1100
filename: !text "F"
!fill $1100-*,0
    jmp $1100
