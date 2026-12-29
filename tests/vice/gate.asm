*=$1000
    sei
    cld
    tsx
    stx $3000
    lda #0
    sta $3001
    lda $01
    sta $3002
    jsr check
    ; A non-cartridge CHROUT tail call, then a missing OPEN.
    lda #$41
    jsr $ffd2
    jsr check
    lda #1
    ldx #<name
    ldy #>name
    jsr $ffbd
    lda #2
    ldx #8
    ldy #2
    jsr $ffba
    jsr $ffc0
    bcc fail
    cmp #4
    bne fail
    jsr check
    ; V6 SAVE still acknowledges and returns without writing.
    jsr callSave
    bcs fail
    jsr check
    jsr $ffe7
    jsr check
    tsx
    cpx $3000
    bne fail
    lda #$5a
    sta $3003
fail:
    jmp $1100
callSave:
    jmp ($0332)
check:
    lda $01
    cmp $3002
    bne fail
    ldx #17
-   lda $035a,x
    cmp expected,x
    bne fail
    dex
    bpl -
    inc $3001
    rts
name: !text "Z"
expected:
    !fill 18, $aa
!fill $1100-*,0
    jmp $1100
