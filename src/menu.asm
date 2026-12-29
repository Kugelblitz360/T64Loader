!cpu 6510
* = $0801
    !byte $0b,$08,10,0,$9e
    !text "2061"
    !byte 0,0,0

; Builder appends seven 32-byte slots, count, screen and colour pages.
slots = $0a00
count = slots+224
screen = $0b00
colours = $0f00
    cld
    lda #$37
    sta $01
    lda #0
    sta $d021
    sta selected
    sta $d015
    lda #6
    sta $d020
    lda #$15
    sta $d018
    ldx #0
paint:
!for i,0,3 {
    lda screen+256*i,x
    sta $0400+256*i,x
    lda colours+256*i,x
    sta $d800+256*i,x
}
    inx
    bne paint
    jsr invert
    cli
poll:
    sei
    lda #$ff
    sta $dc00
    lda $dc00
sample:
    eor #$ff
    and #$13
    cli
    cmp previous
    beq keyboard
    sta previous
    cmp #16
    bcs launch
    cmp #1
    beq up
    cmp #2
    beq down
keyboard:
    jsr $ffe4
    cmp #13
    beq launch
    cmp #32
    beq launch
    cmp #145
    beq up
    cmp #17
    beq down
    sec
    sbc #49
    cmp count
    bcs poll
    sta selected
    jmp launch
up:
    jsr invert
    lda selected
    bne +
    lda count
+   sec
    sbc #1
    jmp update
down:
    jsr invert
    lda selected
    clc
    adc #1
    cmp count
    bcc update
    lda #0
update:
    sta selected
    jsr invert
    jmp poll

; Copy both the name and final jump out of the way of the incoming PRG.
launch:
    sei
    jsr offset
    ldy #0
-   lda slots,x
    sta $02a7,y
    inx
    iny
    cpy #19
    bne -
    ldx #endstub-stub-1
-   lda stub,x
    sta $02ba,x
    dex
    bpl -
    lda #147
    jsr $ffd2
    lda #1
    ldx #8
    ldy #1
    jsr $ffba
    lda $02a7
    ldx #$a8
    ldy #2
    jsr $ffbd
    jmp $02ba
stub:
!pseudopc $02ba {
    lda #0
    jsr $ffd5
    bcs error
    sei
    jmp ($02b8)
error:
    inc $d020
    jmp error
}
endstub:
offset:
    lda selected
    !for j,1,5 { asl }
    tax
    rts
invert:
    jsr offset
    lda slots+19,x
    sta read+1
    sta write+1
    lda slots+20,x
    sta read+2
    sta write+2
    ldx #33
read:
    lda $ffff,x
    eor #$80
write:
    sta $ffff,x
    dex
    bpl read
    rts
selected: !byte 0
previous: !byte $ff
    !fill slots-*,0
