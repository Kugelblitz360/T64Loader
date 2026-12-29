*=$1000
    !byte $00,$00,$00
    sei
    cld
    lda #0
    sta $d020
    lda #4
    ldx #<name
    ldy #>name
    jsr $ffbd
    lda #1
    ldx #8
    ldy #0
    jsr $ffba
    lda #0
    ldx #$11
    ldy #$40
    jsr $ffd5
    bcs fail
    stx $3000
    sty $3001
    lda $d020
    and #15
    sta $3002
    lda #3
    ldx #<col
    ldy #>col
    jsr $ffbd
    lda #1
    ldx #8
    ldy #1
    jsr $ffba
    lda #0
    jsr $ffd5
    bcs fail
    lda $d800
    and #15
    sta $3003
    lda $dbff
    and #15
    sta $3004
    lda $d030
    sta $3005
    lda #$5a
    sta $3006
fail:
    lda #$36
    sta $01
    jmp $1100
name: !text "DATA"
col: !text "COL"
!fill $1100-*,0
    jmp $1100
