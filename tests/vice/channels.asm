*=$1000
sei
ldx #0
- lda #$ee
sta $2000,x
inx
bne -
lda #9
ldx #<seq
ldy #>seq
jsr $ffbd
lda #2
ldx #8
ldy #2
jsr $ffba
jsr $ffc0
sta $2000
lda #4
ldx #<rel
ldy #>rel
jsr $ffbd
lda #3
ldx #8
ldy #3
jsr $ffba
jsr $ffc0
sta $2001
lda #0
jsr $ffbd
lda #15
ldx #8
ldy #15
jsr $ffba
jsr $ffc0
sta $2002
lda $98
sta $2003
ldx #2
jsr $ffc6
jsr $ffcf
sta $2004
jsr $ffe4
sta $2005
jsr $ffcc
ldx #15
jsr $ffc9
ldx #0
- lda command,x
jsr $ffd2
inx
cpx #6
bne -
jsr $ffcc
ldx #15
jsr $ffc6
ldx #0
- jsr $ffcf
sta $2010,x
inx
cpx #12
bne -
jsr $ffcc
ldx #3
jsr $ffc6
ldx #0
- jsr $ffcf
sta $2020,x
inx
cpx #6
bne -
jsr $ffb7
sta $2026
jsr $ffcc
jsr errorTests
ldx #2
jsr $ffc6
lda #2
sta count
lda #0
sta count+1
sta bad
loop:
jsr $ffcf
cmp count
beq +
inc bad
+ inc count
bne +
inc count+1
+ lda count+1
cmp #40
bne loop
lda bad
sta $2006
jsr $ffb7
sta $2007
jsr $ffcc
lda #2
jsr $ffc3
lda #3
jsr $ffc3
lda #15
jsr $ffc3
lda $98
sta $2008
lda #4
ldx #<prg
ldy #>prg
jsr $ffbd
lda #4
ldx #8
ldy #4
jsr $ffba
jsr $ffc0
ldx #4
jsr $ffc6
ldx #0
- jsr $ffcf
sta $2030,x
inx
cpx #6
bne -
jsr $ffcc
jsr $ffe7
lda $98
sta $2009
lda #$aa
sta $200a
jmp $1200
errorTests:
    ldx #15
    jsr $ffc9
    ldx #0
-   lda absent,x
    jsr $ffd2
    inx
    cpx #6
    bne -
    jsr $ffcc
    jsr readError
    sta $2040
    stx $2041
    ldx #15
    jsr $ffc9
    ldx #0
-   lda tooFar,x
    jsr $ffd2
    inx
    cpx #6
    bne -
    jsr $ffcc
    jsr readError
    sta $2042
    stx $2043
    ldx #3
    jsr $ffc9
    sta $2044
    jsr readError
    sta $2045
    stx $2046
    rts
readError:
    ldx #15
    jsr $ffc6
    jsr $ffcf
    pha
    jsr $ffcf
    pha
    jsr $ffcc
    pla
    tax
    pla
    rts
absent: !byte $50,$63,2,31,1,13
tooFar: !byte $50,$63,1,0,9,13
seq: !text "0:ABC,S,R"
rel: !text "DATA"
prg: !text "CODE"
command: !byte $50,$63,1,31,3,13
count: !word 0
bad: !byte 0
!fill $1200-*,0
jmp $1200
