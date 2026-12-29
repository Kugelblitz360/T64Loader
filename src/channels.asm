; Experimental device-8 KERNAL channels. Included before V6's TAPESTART.
; The resident block is independent of the V6 tape-buffer code.
chInstall:
    ldx #0
-   lda chImage,x
    sta $c000,x
    lda chImage+$100,x
    sta $c100,x
    lda chImage+$200,x
    sta $c200,x
    lda chImage+$300,x
    sta $c300,x
    lda chImage+$400,x
    sta $c400,x
    lda chImage+$500,x
    sta $c500,x
    lda chImage+$600,x
    sta $c600,x
    lda #0
    sta $c700,x
    inx
    bne -
    ldx #19
-   lda chVectors,x
    sta $031a,x
    dex
    bpl -
    rts
chVectors:
    !word chOpen,chClose,chInput,chOutput,chClear,chRead,chWrite,$f6ed,chGet,chAll

; 16 secondary addresses. KERNAL itself limits concurrent logical files to ten.
used=$c700
baseL=$c710
baseM=$c720
baseH=$c730
sizeL=$c740
sizeH=$c750
posL=$c760
posH=$c770
recLen=$c780
hdr=$c790
loadL=$c7a0
loadH=$c7b0
remain=$c7c0
inSA=$c7d0
outSA=$c7d1
cmdLen=$c7d2
cmd=$c7d3
tmpL=$c7da
tmpH=$c7db
statusPos=$c7dc
slot=$c7dd
nameLen=$c7de
filename=$c7e0
lat=$0259
fat=$0263
sat=$026d
nopen=$98

chImage:
!pseudopc $c000 {
; Entry points use the stock C64 KERNAL ROM for non-cartridge devices.
chOpen:
    lda $ba
    cmp #8
    beq +
    jmp $f34a
+   lda $b8
    jsr findLF
    bcs +
    lda #2
    sec
    rts
+   ldx nopen
    cpx #10
    bcc +
    lda #1
    sec
    rts
+   lda $b9
    and #15
    tax
    lda used,x
    beq +
    lda #2
    sec
    rts
+   cpx #15
    bne chFile
    lda $b7
    beq register
    cmp #7
    bcs badCommand
    sta cmdLen
    ldy #0
-   lda ($bb),y
    sta cmd,y
    iny
    cpy cmdLen
    bcc -
    jsr execute
    jmp register
badCommand:
    jsr syntax
    jmp register
chFile:
    jsr lookup
    bcc register
    lda #4
    sec
    rts
register:
    lda $b9
    and #15
    tax
    lda #1
    sta used,x
    ldy nopen
    lda $b8
    sta lat,y
    lda #8
    sta fat,y
    txa
    ora #$60
    sta sat,y
    inc nopen
    lda #0
    sta $90
    clc
    rts

; A = logical file. Return X = table index, carry clear on hit.
findLF:
    ldx nopen
-   dex
    bmi noLF
    cmp lat,x
    bne -
    clc
    rts
noLF:
    sec
    rts
findCart:
    pha
    jsr findLF
    bcs foreign
    lda fat,x
    cmp #8
    bne foreign
    lda sat,x
    and #15
    tay
    lda used,y
    beq foreign
    pla
    clc
    rts
foreign:
    pla
    sec
    rts
chClose:
    jsr findCart
    bcc +
    jmp $f291
+   lda #0
    sta used,y
    cpy inSA
    bne +
    jsr clearIn
+   cpy outSA
    bne +
    txa
    pha
    jsr clearOut
    pla
    tax
+   dec nopen
    ldy nopen
    lda lat,y
    sta lat,x
    lda fat,y
    sta fat,x
    lda sat,y
    sta sat,x
    clc
    rts

chInput:
    txa
    jsr findCart
    bcc +
    tax
    jmp $f20e
+   sty inSA
    lda #8
    sta $99
    bne channelReady
chOutput:
    txa
    jsr findCart
    bcc +
    tax
    jmp $f250
+   cpy #15
    beq +
    jsr protect
    lda #7
    sec
    rts
+   sty outSA
    lda #8
    sta $9a
    lda #0
    sta cmdLen
channelReady:
    lda #0
    sta $90
    clc
    rts
chAll:
    ldx #15
    lda #0
-   sta used,x
    dex
    bpl -
    sta nopen
chClear:
    jsr clearIn
    jsr clearOut
    jmp $f333
clearIn:
    lda $99
    cmp #8
    bne +
    lda #0
    sta $99
+   rts
clearOut:
    lda $9a
    cmp #8
    bne +
    lda #3
    sta $9a
    lda cmdLen
    beq +
    jsr execute
+   rts

; Parse [0:]NAME[,P|S|L][,R]. Require a complete padded match.
lookup:
    ldy #0
    lda $b7
    beq notName
    lda ($bb),y
    cmp #$30
    bne parseName
    iny
    cpy $b7
    beq noPrefix
    lda ($bb),y
    cmp #$3a
    bne noPrefix
    iny
    bne parseName
noPrefix:
    dey
parseName:
    lda #0
    sta nameLen
-   cpy $b7
    beq nameDone
    lda ($bb),y
    cmp #$2c
    beq suffix
    sty slot
    ldy nameLen
    cpy #16
    bcs notName
    sta filename,y
    inc nameLen
    ldy slot
    iny
    bne -
suffix:
    iny
    cpy $b7
    beq nameDone
    lda ($bb),y
    cmp #$57
    beq writeDenied
    cmp #$41
    beq writeDenied
    cmp #$4c
    beq nameDone
    cmp #$50
    beq suffix
    cmp #$53
    beq suffix
    cmp #$52
    beq suffix
    cmp #$2c
    beq suffix
notName:
    jsr missing
    sec
    rts
writeDenied:
    jsr protect
    sec
    rts
nameDone:
    ldy nameLen
    beq notName
    lda #32
-   cpy #16
    beq scan
    sta filename,y
    iny
    bne -
scan:
    php
    sei
    cld
    lda $01
    pha
    lda #$37
    sta $01
    lda #0
    sta $de00
    sta slot
    lda filename
    cmp #$24
    bne normalScan
    lda nameLen
    cmp #1
    bne scanFail
    lda #<catalogueEntry
    sta $ae
    lda #>catalogueEntry
    sta $af
    lda #200             ; outside the permitted slot range, zero in metadata
    sta slot
    jmp scanHit
normalScan:
    lda #<DIR
    sta $ae
    lda #>DIR
    sta $af
scanEntry:
    lda slot
    cmp COUNT
    bcs scanFail
    ldy #0
    lda ($ae),y
    beq scanNext
    ldy #31
-   lda ($ae),y
    cmp filename-16,y
    bne scanNext
    dey
    cpy #16
    bcs -
    bcc scanHit
scanNext:
    inc slot
    lda $ae
    clc
    adc #32
    sta $ae
    bcc scanEntry
    inc $af
    bne scanEntry
scanFail:
    jsr disable
    pla
    sta $01
    plp
    jmp notName
scanHit:
    ldy slot
    lda recordTable,y
    sta recLen,x
    sta remain,x
    ldy #1
    lda ($ae),y
    cmp #$82
    beq +
    lda #0
    beq setHeader
+   lda #2
setHeader:
    sta hdr,x
    iny
    lda ($ae),y
    sta loadL,x
    iny
    lda ($ae),y
    sta loadH,x
    iny
    sec
    lda ($ae),y
    sbc loadL,x
    sta sizeL,x
    iny
    lda ($ae),y
    sbc loadH,x
    sta sizeH,x
    ldy #8
    lda ($ae),y
    sta baseL,x
    iny
    lda ($ae),y
    clc
    adc #>(TAPESTART-$8000)
    sta baseM,x
    iny
    lda ($ae),y
    adc #0
    sta baseH,x
    lda #0
    sta posL,x
    sta posH,x
    jsr disable
    pla
    sta $01
    plp
    jsr okStatus
    clc
    rts
disable:
    lda #$80
    sta $de00
    rts

chGet:
    pha
    lda $99
    cmp #8
    beq fromCart
    pla
    jmp $f13e
chRead:
    pha
    lda $99
    cmp #8
    beq fromCart
    pla
    jmp $f157
fromCart:
    pla
    stx restoreX+1
    sty restoreY+1
    php
    sei
    cld
    lda #0
    sta $90
    ldx inSA
    cpx #15
    bne readData
    ldy statusPos
statusText:
    lda okText,y
    inc statusPos
    cmp #13
    beq +
    jmp returnByte
+
    jsr okStatus
    lda #13
    jmp lastByte
readData:
    lda hdr,x
    beq payload
    dec hdr,x
    beq highByte
    lda loadL,x
    jmp returnByte
highByte:
    lda loadH,x
    jmp returnByte
payload:
    lda recLen,x
    beq +
    lda remain,x
    beq exhausted
+   jsr inRange
    bcc loadByte
exhausted:
    lda #13
    jmp lastByte
loadByte:
    lda $01
    pha
    lda #$37
    sta $01
    clc
    lda baseL,x
    adc posL,x
    sta fetch+1
    lda baseM,x
    adc posH,x
    tay
    lda baseH,x
    adc #0
    asl
    asl
    asl
    sta tmpH
    tya
    lsr
    lsr
    lsr
    lsr
    lsr
    ora tmpH
    sta $de00
    tya
    and #31
    ora #$80
    sta fetch+2
fetch:
    ldy $8000
    jsr disable
    pla
    sta $01
    inc posL,x
    bne +
    inc posH,x
+   lda recLen,x
    beq +
    dec remain,x
    beq lastY
+   jsr inRange
    tya
    bcc returnByte
lastY:
    tya
lastByte:
    pha
    lda #64
    sta $90
    pla
returnByte:
    plp
restoreX:
    ldx #0
restoreY:
    ldy #0
    ora #0
    clc
    rts
inRange:
    lda posL,x
    cmp sizeL,x
    lda posH,x
    sbc sizeH,x
    rts

chWrite:
    pha
    lda $9a
    cmp #8
    beq +
    pla
    jmp $f1ca
+   pla
    stx writeX+1
    sty writeY+1
    pha
    ldx cmdLen
    cpx #6
    bcs +
    sta cmd,x
    inc cmdLen
+   pla
writeX:
    ldx #0
writeY:
    ldy #0
    clc
    rts

; Position command via OPEN 15 or CHKOUT / CHROUT / CLRCHN.
; P, channel (+96 allowed), record low, high, optional byte (1-based).
execute:
    php
    cld
    jsr parseCmd
    lda #0
    sta cmdLen
    plp
    rts
parseCmd:
    lda cmd
    cmp #$49
    bne +
    jmp okStatus
+
    cmp #$50
    bne badJump
    lda cmdLen
    cmp #4
    bcc badJump
    cmp #6
    bne +
    lda cmd+5
    cmp #13
    bne badJump
+   jmp parseChannel
badJump:
    jmp syntax
notThere:
    jmp noRecord
parseChannel:
    lda cmd+1
    and #15
    tax
    lda used,x
    beq notThere
    lda recLen,x
    beq notThere
    lda cmd+2
    sec
    sbc #1
    sta tmpL
    lda cmd+3
    sbc #0
    sta tmpH
    bcc noRecord
    lda #0
    ldy cmdLen
    cpy #5
    bcc haveByte
    bne explicitByte
    lda cmd+4
    cmp #13              ; PRINT# with record number only
    bne explicitByte
    lda #0
    beq haveByte
explicitByte:
    lda cmd+4
    beq badByte
    sec
    sbc #1
    cmp recLen,x
    bcs badByte
haveByte:
    sta offsetIn+1
    sta seekL+1
    lda #0
    sta seekH+1
    ldy recLen,x
-   clc
    lda seekL+1
    adc tmpL
    sta seekL+1
    lda seekH+1
    adc tmpH
    sta seekH+1
    bcs noRecord
    dey
    bne -
seekL:
    lda #0
    cmp sizeL,x
seekH:
    lda #0
    sbc sizeH,x
    bcs noRecord
    lda seekL+1
    sta posL,x
    lda seekH+1
    sta posH,x
    lda recLen,x
    sec
offsetIn:
    sbc #0
    sta remain,x
okJump:
    jmp okStatus
badByte:
    ldy #<byteText
    lda #>byteText
    jmp setStatus
noRecord:
    ldy #<recordText
    lda #>recordText
    jmp setStatus
syntax:
    ldy #<syntaxText
    lda #>syntaxText
    jmp setStatus
missing:
    ldy #<missingText
    lda #>missingText
    jmp setStatus
protect:
    ldy #<protectText
    lda #>protectText
    jmp setStatus
okStatus:
    ldy #<okText
    lda #>okText
setStatus:
    sty statusText+1
    sta statusText+2
    lda #0
    sta statusPos
    rts
okText:      !text "00,OK,00,00",13
syntaxText:  !text "30,SYNTAX ERROR,00,00",13
missingText: !text "62,FILE NOT FOUND,00,00",13
protectText: !text "26,WRITE PROTECT ON,00,00",13
recordText:  !text "50,RECORD NOT PRESENT,00,00",13
byteText:    !text "51,OVERFLOW IN RECORD,00,00",13
chEnd:
}
!if chEnd > $c700 { !error "Channel code overflow" }
!fill $700-(chEnd-$c000),0
!align 255,0,0
!text "T64REL01"
recordTable:
!fill 216,0
catalogueEntry:
!fill 32,0
TAPESTART:
!if TAPESTART > $9f00 { !error "No space for directory" }
