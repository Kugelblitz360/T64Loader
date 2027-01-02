; Probe the 1541 directory from ROM. X = one-based slot, Y = name length.
; The mask starts 40 bytes before the end of the optional prefix.
; Only literal names qualify. No bus traffic for startup, wildcards or prefixes.
preferDisk:
    lda $ba
    cmp #8
    bne cartDefault
    tya
    beq cartDefault
    cmp #16
    beq +
    clc
    adc #nameBase
    tay
    tya
    pha
-   lda (ptr),y
    cmp #32
    bne shortName
    iny
    cpy #nameBase+16
    bne -
    pla
    sec
    sbc #nameBase
    tay
+   tya
    pha
    txa
    and #7
    tay
    txa
    lsr
    lsr
    lsr
    tax
    lda priorityBits,y
    and priorityMask,x
    tax
    pla
    tay
    cpx #0
    beq cartDefault
    ; Never take over an already open physical directory/read channel.
    ldx $98
-   dex
    bmi probe
    lda $0263,x
    cmp #8
    bne -
    lda $026d,x
    and #15
    bne -
    beq cartDefault
shortName:
    pla
cartDefault:
    clc
    rts
priorityBits: !byte 1,2,4,8,16,32,64,128
probe:
    tya
    tax
    lda $90
    pha
    lda #0
    sta $90
    lda #8
    jsr $ffb1                  ; LISTEN
    bit $90
    bmi noDevice
    lda #$f0
    jsr $ff93                  ; OPEN directory on SA 0
    lda #$24
    jsr $ffa8
    lda #$30
    jsr $ffa8
    lda #$3a
    jsr $ffa8
    ldy #nameBase
-   lda (ptr),y
    jsr $ffa8
    iny
    dex
    bne -
    jsr $ffae                  ; UNLISTEN
    lda #8
    jsr $ffb4
    lda #$60
    jsr $ff96                  ; TALK SA 0
    ; 32-byte BASIC header, then link and block count. A file line
    ; starts with spaces and a quote. BLOCKS FREE has no opening quote.
    ldx #36
-   jsr $ffa5
    lda $90
    bne absent
    dex
    bne -
    ldx #4
-   jsr $ffa5
    ldy $90
    bne absent
    cmp #$22
    beq present
    cmp #32
    bne absent
    dex
    bne -
absent:
    clc
present:
    php
    jsr $ffab
    lda #8
    jsr $ffb1
    lda #$e0
    jsr $ff93
    jsr $ffae
    plp
    jmp probeDone
noDevice:
    clc
probeDone:
    sei
    pla
    sta $90
    rts
    !align 255,216,0
priorityMask:
    !fill 32,0
