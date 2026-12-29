; T64Loader experimental ROM-resident device 8, stock C64 KERNAL
; Assemble directly with ACME. Patch the last metadata page with t64cart.py.
; All private resident code and data live in the cassette buffer.
lat=$0259
fat=$0263
sat=$026d
nopen=$98
ptr=$ae
DIR=TAPESTART+$40
COUNT=TAPESTART+$22
*=$8000
    !word cold,install
    !byte $c3,$c2,$cd,$38,$30

cold:
    sei
    cld
    ldx #$ff
    txs
    stx $d016
    jsr $fda3
    jsr $fd50
    lda #$a0
    sta $0284
    jsr $fd15
    jsr $ff5b
    lda #$69
    sta $0316
    jsr $e453
    jsr $e3bf
    jsr install
    lda DIR
    beq basic
    lda DIR+16
    cmp #$21
    bne basic
    ldx #0
    ldy #2
pair:
    jsr digit
    asl
    asl
    asl
    asl
    sta action,y
    jsr digit
    ora action,y
    sta action,y
    dey
    bne pair
    sty $b7
    sty savedA+1
    jsr load
    bcs basic
    php
    jmp startProgram
digit:
    inx
    lda DIR+16,x
    sec
    sbc #$30
    bcc invalid
    cmp #10
    bcc valid
    sbc #7
    cmp #10
    bcc invalid
    cmp #16
    bcs invalid
valid:
    rts
invalid:
    pla
    pla
basic:
    lda #<$e39a
    sta action+1
    lda #>$e39a
    sta action+2
    lda #$20
    pha                       ; BASIC starts with interrupts enabled
startProgram:
    lda $01
    pha
    jmp tail

install:
    php
    sei
    lda #0
    ldy #ramEnd-codeEnd
-   sta codeEnd-1,y
    dey
    bne -
    ldy #codeEnd-$033c
-   lda image-1,y
    sta $033b,y
    dey
    bne -
    ldx #25
-   lda vectors,x
    sta $031a,x
    dex
    bpl -
    plp
    rts
vectors:
    !word vOpen,vClose,vInput,vOutput,vClear,vRead,vWrite,$f6ed,vGet,vAll
    !word $fe66,vLoad,vSave

; Each stub's JSR return low byte selects its corresponding ROM handler.
; The high byte is discarded. All stubs must be on the same page.
image:
!pseudopc $033c {
vOpen:   jsr gate
vClose:  jsr gate
vInput:  jsr gate
vOutput: jsr gate
vClear:  jsr gate
vRead:   jsr gate
vWrite:  jsr gate
vGet:    jsr gate
vAll:    jsr gate
vLoad:   jsr gate
gate:
    sta savedA+1
    stx savedX+1
    sty savedY+1
    pla
    tax
    pla
    php
    sei
    cld
    lda $01
    pha
    lda #$37
    sta $01
    lda #0
    sta $de00
    jmp dispatch
leave:
    lda #$80
    sta $de00
    pla
    sta $01
    plp
savedX: ldx #0
savedY: ldy #0
savedA: lda #0
action:
    clc                        ; CLC/SEC + RTS, or JMP to stock service
    rts
    nop
vSave:
    clc
    rts

; Fetch from the caller's address space, including RAM hidden by bank 0.
getName:
    lda #$80
    sta $de00
    lda ($bb),y
    stx $de00                  ; X=0
    rts
; Read one stream byte or copy to the next page boundary, then restore ROM 0.
getByte:
    sta $de00
fetch:
    lda $8000,y
    stx $de00
    rts
copy:
    sta $de00
    lda #$33
    sta $01
block:
    lda $8000,y
    sta (ptr),y
    iny
stopY:
    cpy #0
    bne block
    lda #$37
    sta $01
    stx $de00
    rts

codeEnd:
; Four bytes per KERNAL file-table index. No extra allocation for channel 15.
slot       = codeEnd+0
posL       = codeEnd+10
posH       = codeEnd+20
remain     = codeEnd+30
inIndex    = codeEnd+40
cmdLen     = codeEnd+41
cmd        = codeEnd+42
statusPos  = codeEnd+48
statusID   = codeEnd+49
; Transient working bytes. Nothing is reserved in the application's RAM.
oldL       = codeEnd+50
oldH       = codeEnd+51
tempL      = codeEnd+52
tempH      = codeEnd+53
sizeL      = codeEnd+54
sizeH      = codeEnd+55
rec        = codeEnd+56
bank       = codeEnd+57
offset     = codeEnd+58
nameLen    = codeEnd+59
first      = codeEnd+60
; Selected stream only. fetch+2 is the current high byte of its address.
curBank    = codeEnd+61
curLow     = codeEnd+62
leftL      = codeEnd+63
leftH      = codeEnd+64
header     = codeEnd+65
ramEnd = codeEnd+66
}
!if ramEnd > $0400 { !error "Cassette buffer overflow" }

; X is an offset in steps of three, so the handler table has a pad byte.
handlers:
    !word chOpen-1
    !byte 0
    !word chClose-1
    !byte 0
    !word chInput-1
    !byte 0
    !word chOutput-1
    !byte 0
    !word chClear-1
    !byte 0
    !word chRead-1
    !byte 0
    !word chWrite-1
    !byte 0
    !word chGet-1
    !byte 0
    !word chAll-1
    !byte 0
    !word load-1
dispatch:
    lda ptr
    sta oldL
    lda ptr+1
    sta oldH
    jsr invoke
    sta savedA+1
    lda #$18
    bcc +
    lda #$38
+   sta action
    lda #$60
    sta action+1
    jmp restore
invoke:
    lda handlers+1-(vOpen+2-$0300),x
    pha
    lda handlers-(vOpen+2-$0300),x
    pha
    ldx savedX+1
    lda savedA+1
    rts
; Tail calls must run after unmapping the cartridge. Discard invoke's return.
foreign:
    stx action+1
    sty action+2
    pla
    pla
    lda oldL
    sta ptr
    lda oldH
    sta ptr+1
tail:
    lda #$4c
    sta action
    jmp leave
restore:
    lda oldL
    sta ptr
    lda oldH
    sta ptr+1
    jmp leave

; Latched input index is valid only when $99=8. Output 8 always means SA 15.
chOpen:
    lda $ba
    cmp #8
    beq +
    ldx #<$f34a
    ldy #>$f34a
    jmp foreign
+   lda $b8
    jsr findLF
    bcs +
already:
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
    jsr findSA
    bcc already
    lda $b9
    and #15
    cmp #15
    bne chFile
    lda $b7
    beq register
    cmp #7
    bcs badCommand
    sta cmdLen
    ldy #0
    ldx #0
-   jsr getName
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
    bcc +
    lda #4
    sec
    rts
+   ldx nopen
    lda offset
    sta slot,x
    jsr meta
    lda rec
    sta remain,x
    ldy #1
    lda (ptr),y
    cmp #$82
    bne +
    lda #$fe                 ; -2 and -1 are PRG address bytes
    sta posL,x
    lda #$ff
    bne ++
+   lda #0
    sta posL,x
++  sta posH,x
    jsr okStatus
register:
    ldx nopen
    lda $b8
    sta lat,x
    lda #8
    sta fat,x
    lda $b9
    and #15
    ora #$60
    sta sat,x
    inc nopen
    jmp channelReady

findSA:
    and #15
    ora #$60
    ldx nopen
-   dex
    bmi noLF
    cmp sat,x
    bne -
    ldy fat,x
    cpy #8
    bne -
    clc
    rts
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
    jsr findLF
    bcs noLF
    lda fat,x
    cmp #8
    bne noLF
    lda sat,x
    and #15
    clc
    rts
chClose:
    jsr findLF
    bcs stockClose
    lda fat,x
    cmp #8
    beq localClose
    ; A stock CLOSE moves the last file into the vacated table entry too.
    ldy nopen
    dey
    jsr moveState
stockClose:
    ldx #<$f291
    ldy #>$f291
    jmp foreign
localClose:
    lda sat,x
    cmp #$6f
    bne +
    txa
    pha
    jsr clearOut
    pla
    tax
+   cpx inIndex
    bne +
    jsr clearIn
+   dec nopen
    ldy nopen
    lda lat,y
    sta lat,x
    lda fat,y
    sta fat,x
    lda sat,y
    sta sat,x
moveState:
    cpy inIndex
    bne +
    stx inIndex
+   lda slot,y
    sta slot,x
    lda posL,y
    sta posL,x
    lda posH,y
    sta posH,x
    lda remain,y
    sta remain,x
    clc
    rts
chInput:
    txa
    jsr findCart
    bcc +
    ldx #<$f20e
    ldy #>$f20e
    jmp foreign
+   stx inIndex
    cmp #15
    beq +
    jsr prime
+   lda #8
    sta $99
    bne channelReady
chOutput:
    txa
    jsr findCart
    bcc +
    ldx #<$f250
    ldy #>$f250
    jmp foreign
+   cmp #15
    beq +
    jsr protect
    lda #7
    sec
    rts
+   lda #8
    sta $9a
    lda #0
    sta cmdLen
channelReady:
    lda #0
    sta $90
    clc
    rts
chAll:
    lda #0
    sta nopen
chClear:
    jsr clearIn
    jsr clearOut
    ldx #<$f333
    ldy #>$f333
    jmp foreign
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

; Cartridge-off reads avoid reserving a 16-byte name buffer and allow names
; under $8000-$9fff. OPEN compares padded names. LOAD keeps V6 prefix matching.
lookup:
    ldx #0
    ldy #0
    lda $b7
    beq notName
    jsr getName
    cmp #$30
    bne parseName
    iny
    cpy $b7
    beq noPrefix
    jsr getName
    cmp #$3a
    bne noPrefix
    iny
    bne parseName
noPrefix:
    dey
parseName:
    sty first
-   cpy $b7
    beq nameDone
    jsr getName
    cmp #$2c
    beq suffixStart
    iny
    bne -
suffixStart:
    sty nameLen
suffix:
    iny
    cpy $b7
    beq parsed
    jsr getName
    cmp #$57
    beq writeDenied
    cmp #$41
    beq writeDenied
    cmp #$4c
    beq parsed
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
    sty nameLen
parsed:
    lda nameLen
    sec
    sbc first
    beq notName
    sta nameLen
    lda #1
    bne scan
loadName:
    ldx #0
    stx first
    lda $b7
    sta nameLen
    txa
scan:
    sta rec                  ; 0 LOAD, 1 OPEN
    lda nameLen
    cmp #17
    bcs notName
    cmp #1
    bne normalScan
    ldy first
    jsr getName
    cmp #$24
    bne +
    lda #200
    sta offset
    jmp point
+   cmp #$2a
    bne normalScan
    lda #0
    sta nameLen
normalScan:
    lda COUNT+1
    bne notName
    lda COUNT
    cmp #(($a000-DIR)/32)+1
    bcs notName
    lda #0
    sta offset
scanEntry:
    lda offset
    cmp COUNT
    bcs notName
    jsr point
    ldy #0
    lda (ptr),y
    beq nextSlot
    lda rec
    bne checkName
    iny
    lda (ptr),y
    cmp #$82
    bne nextSlot
checkName:
    lda nameLen
    beq matched
    lda #0
    sta tempL
compare:
    lda tempL
    cmp nameLen
    bcs padding
    clc
    adc first
    tay
    jsr getName
    jmp compareByte
padding:
    lda rec
    beq matched
    lda #32
compareByte:
    pha
    lda tempL
    ora #16
    tay
    pla
    cmp (ptr),y
    bne nextSlot
    inc tempL
    cpy #31
    bne compare
matched:
    clc
    rts
nextSlot:
    inc offset
    bne scanEntry
; Offset 200 denotes the synthetic BASIC directory.
point:
    lda offset
    cmp #200
    bne +
    lda #<catalogueEntry
    sta ptr
    lda #>catalogueEntry
    sta ptr+1
    clc
    rts
+   asl
    asl
    asl
    asl
    asl
    clc
    adc #<DIR
    sta ptr
    lda #>DIR
    adc #0
    sta ptr+1
    lda offset
    lsr
    lsr
    lsr
    clc
    adc ptr+1
    sta ptr+1
    clc
    rts
; Recover immutable attributes from the T64 entry at OPEN, CHKIN or seek.
meta:
    lda slot,x
    sta offset
    jsr point
length:
    ldy offset
    lda recordTable,y
    sta rec
    ldy #4
    lda (ptr),y
    ldy #2
    sec
    sbc (ptr),y
    sta sizeL
    ldy #5
    lda (ptr),y
    ldy #3
    sbc (ptr),y
    sta sizeH
    rts

; Add the 16-bit stream position to the little-endian file offset.
; Return A=Magic Desk bank, Y=low address, tempH=high ROM address.
address:
    clc
    ldy #8
    lda (ptr),y
    adc tempL
    pha
    iny
    lda (ptr),y
    adc tempH
    sta tempH
    iny
    lda (ptr),y
    adc #0
    cmp #16
    bcs overflow
    asl
    asl
    asl
    sta bank
    lda tempH
    clc
    adc #>(TAPESTART-$8000)
    sta tempH
    ror
    lsr
    lsr
    lsr
    lsr
    clc
    adc bank
    sta bank
    lda tempH
    and #31
    ora #$80
    sta tempH
    pla
    tay
    lda bank
    bmi badBank
    clc
    rts
overflow:
    pla
badBank:
    sec
    rts

load:
    lda savedA+1
    bne loadFail
    sta $90
    sta $93
    jsr loadName
    bcs loadFail
    jsr length
    lda sizeL
    ora sizeH
    beq loadFail
    ldy #3
    lda (ptr),y
    cmp #4
    bcc loadFail
    ldy #4
    lda (ptr),y
    sta oldL
    iny
    lda (ptr),y
    sta oldH
    ora oldL
    beq loadReady
    ldy #2
    lda (ptr),y
    cmp oldL
    iny
    lda (ptr),y
    sbc oldH
    bcs loadFail
loadReady:
    lda #0
    sta tempL
    sta tempH
    jsr address
    bcs loadFail
    sty offset
    lda tempH
    sta block+2
    ldy #2
    lda (ptr),y
    sec
    sbc offset
    sta tempL
    iny
    lda (ptr),y
    sbc #0
    sta ptr+1
    lda tempL
    sta ptr
    jmp pages
loadFail:
    lda #4
    sec
    rts
pages:
    ; Index by the source low byte. Adjust the destination base once.
    ldy offset
    tya
    clc
    adc sizeL
    sta sizeL
    lda sizeH
    adc #0
    sta sizeH
    ldx #0
pageLoop:
    lda sizeH
    beq partial
    stx stopY+1
    lda bank
    jsr copy
    dec sizeH
    lda sizeH
    ora sizeL
    beq complete
    inc ptr+1
    inc block+2
    lda block+2
    cmp #$a0
    bne pageLoop
    lda #$80
    sta block+2
    inc bank
    bmi loadFail
    bpl pageLoop
partial:
    lda sizeL
    sta stopY+1
    lda bank
    jsr copy
complete:
    lda oldL
    sta savedX+1
    lda oldH
    sta savedY+1
    lda #0
    clc
    rts

chGet:
    lda $99
    cmp #8
    beq fromCart
    ldx #<$f13e
    ldy #>$f13e
    jmp foreign
chRead:
    lda $99
    cmp #8
    beq fromCart
    ldx #<$f157
    ldy #>$f157
    jmp foreign
fromCart:
    lda #0
    sta $90
    ldx inIndex
    lda sat,x
    cmp #$6f
    beq +
    jmp readData
+
    ldy statusID
    lda statusOffsets,y
    clc
    adc statusPos
    tay
    lda messages,y
    inc statusPos
    cmp #13
    beq +
    clc
    rts
+   jsr okStatus
    lda #13
    jmp lastByte
; Translate once per CHKIN or active-channel seek. Only the selected
; stream has a cached bank and byte count. All ten positions stay independent.
prime:
    jsr meta
    lda #0
    sta header
    lda posL,x
    sta tempL
    lda posH,x
    sta tempH
    cmp #$ff
    bne countBytes
    ldy #1
    lda (ptr),y
    cmp #$82
    bne countBytes
    lda #0
    sta tempL
    sta tempH
    sec
    sbc posL,x
    sta header
countBytes:
    sec
    lda sizeL
    sbc tempL
    sta leftL
    lda sizeH
    sbc tempH
    sta leftH
    lda rec
    beq +
    lda remain,x
    sta leftL
    lda #0
    sta leftH
+   jsr address
    bcs empty
    sta curBank
    sty curLow
    lda tempH
    sta fetch+2
    rts
empty:
    lda #0
    sta leftL
    sta leftH
    rts
readData:
    lda header
    beq payload
    dec header
    lda slot,x
    sta offset
    jsr point
    inc posL,x
    bne +
    inc posH,x
+   lda #3
    sec
    sbc header
    tay
    lda (ptr),y
    clc
    rts
payload:
    lda leftL
    ora leftH
    beq exhausted
    lda curBank
    bmi exhausted
    ldy curLow
    ldx #0
    jsr getByte
    pha
    inc curLow
    bne +
    inc fetch+2
    lda fetch+2
    cmp #$a0
    bne +
    lda #$80
    sta fetch+2
    inc curBank
+   ldx inIndex
    inc posL,x
    bne +
    inc posH,x
+   lda remain,x
    beq +
    dec remain,x
+   lda leftL
    bne +
    dec leftH
+   dec leftL
    lda leftL
    ora leftH
    beq endRead
    pla
    clc
    rts
exhausted:
    lda #13
    jmp lastByte
endRead:
    pla
lastByte:
    ldy #64
    sty $90
    clc
    rts

chWrite:
    lda $9a
    cmp #8
    beq +
    ldx #<$f1ca
    ldy #>$f1ca
    jmp foreign
+   lda savedA+1
    ldx cmdLen
    cpx #6
    bcs +
    sta cmd,x
    inc cmdLen
+   clc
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
    jsr findSA
    bcs notThere
    lda sat,x
    cmp #$6f
    beq notThere
    jsr meta
    lda rec
    beq notThere
    lda cmd+2
    sec
    sbc #1
    sta tempL
    lda cmd+3
    sbc #0
    sta tempH
    bcc notThere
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
    cmp rec
    bcs badByte
haveByte:
    sta nameLen
    sta offset
    lda #0
    sta bank
    ldy rec
-   clc
    lda offset
    adc tempL
    sta offset
    lda bank
    adc tempH
    sta bank
    bcs noRecord
    dey
    bne -
    lda offset
    cmp sizeL
    lda bank
    sbc sizeH
    bcs noRecord
    lda offset
    sta posL,x
    lda bank
    sta posH,x
    lda rec
    sec
    sbc nameLen
    sta remain,x
    cpx inIndex
    bne okJump
    lda $99
    cmp #8
    bne okJump
    jsr prime
okJump:
    jmp okStatus
badByte:
    lda #1
    bne setStatus
noRecord:
    lda #2
    bne setStatus
syntax:
    lda #3
    bne setStatus
missing:
    lda #4
    bne setStatus
protect:
    lda #5
    bne setStatus
okStatus:
    lda #0
setStatus:
    sta statusID
    lda #0
    sta statusPos
    rts
statusOffsets:
    !byte 0,byteText-messages,recordText-messages,syntaxText-messages
    !byte missingText-messages,protectText-messages
messages:
okText:      !text "00,OK,00,00",13
syntaxText:  !text "30,SYNTAX ERROR,00,00",13
missingText: !text "62,FILE NOT FOUND,00,00",13
protectText: !text "26,WRITE PROTECT ON,00,00",13
recordText:  !text "50,RECORD NOT PRESENT,00,00",13
byteText:    !text "51,OVERFLOW IN RECORD,00,00",13
!align 255,0,0
!text "T64REL01"
recordTable:
!fill 216,0
catalogueEntry:
!fill 32,0
TAPESTART:
!if TAPESTART > $9f00 { !error "No space for directory" }
