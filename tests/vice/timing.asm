*=$1000
sei
cld
lda #0
sta $d011
lda $d030
sta $c000
lda #4
ldx #<name
ldy #>name
jsr $ffbd
lda #1
ldx #8
ldy #1
jsr $ffba
lda #0
sta $dd0e
sta $dd0f
lda #$ff
sta $dd04
sta $dd05
sta $dd06
sta $dd07
lda #$51
sta $dd0f
lda #$11
sta $dd0e
lda #0
jsr $ffd5
php
lda #0
sta $dd0e
sta $dd0f
pla
sta $c001
stx $c002
sty $c003
ldx #3
- lda $dd04,x
eor #$ff
sta $c004,x
dex
bpl -
lda $d030
sta $c008
lda $01
sta $c009
lda $ae
sta $c00a
lda $af
sta $c00b
jmp $1100
name: !text "TEST"
!fill $1100-*,0
lda #0
sta $d7ff
jmp $1100
