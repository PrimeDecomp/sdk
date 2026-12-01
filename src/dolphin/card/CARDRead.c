#include <SDKVersion.h>
#include <dolphin/card.h>
#include <dolphin/dsp.h>
#include <dolphin/dvd.h>
#include <dolphin/os.h>

#include <dolphin/CARDPriv.h>

#line 91
s32 __CARDSeek(CARDFileInfo* fileInfo, s32 length, s32 offset, CARDControl** pcard) {
  CARDControl* card;
  CARDDir* dir;
  CARDDir* ent;
  s32 result;
  u16* fat;

#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
  ASSERT(0 <= fileInfo->chan && fileInfo->chan < 2);
  ASSERT(0 <= fileInfo->fileNo && fileInfo->fileNo < CARD_MAX_FILE);
#endif
  result = __CARDGetControlBlock(fileInfo->chan, &card);
  if (result < 0) {
    return result;
  }

#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
  ASSERT(CARDIsValidBlockNo(card, fileInfo->iBlock));
  ASSERT(fileInfo->offset < card->cBlock * card->sectorSize);
#endif
  if (!CARDIsValidBlockNo(card, fileInfo->iBlock) ||
      card->cBlock * card->sectorSize <= fileInfo->offset) {
    return __CARDPutControlBlock(card, CARD_RESULT_FATAL_ERROR);
  }

  dir = __CARDGetDirBlock(card);
  ent = &dir[fileInfo->fileNo];
#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
#line 120 // ASSERT below must report line 120 (debug builds); recompute on edit
  ASSERT(ent->gameName[0] != 0xff);
#endif
  if (ent->length * card->sectorSize <= offset ||
      ent->length * card->sectorSize < offset + length) {
    return __CARDPutControlBlock(card, CARD_RESULT_LIMIT);
  }

  card->fileInfo = fileInfo;
  fileInfo->length = length;
  if (offset < fileInfo->offset) {
    fileInfo->offset = 0;
    fileInfo->iBlock = ent->startBlock;
    if (!CARDIsValidBlockNo(card, fileInfo->iBlock)) {
      return __CARDPutControlBlock(card, CARD_RESULT_BROKEN);
    }
  }
  fat = __CARDGetFatBlock(card);
  while (fileInfo->offset < TRUNC(offset, card->sectorSize)) {
    fileInfo->offset += card->sectorSize;
    fileInfo->iBlock = fat[fileInfo->iBlock];
    if (!CARDIsValidBlockNo(card, fileInfo->iBlock)) {
      return __CARDPutControlBlock(card, CARD_RESULT_BROKEN);
    }
  }

  fileInfo->offset = offset;

  *pcard = card;
  return CARD_RESULT_READY;
}

#line 163
static void ReadCallback(s32 chan, s32 result) {
  CARDControl* card;
  CARDCallback callback;
  u16* fat;
  CARDFileInfo* fileInfo;
  s32 length;

  card = &__CARDBlock[chan];
  if (result < 0) {
    goto error;
  }

  fileInfo = card->fileInfo;
  if (fileInfo->length < 0) {
    result = CARD_RESULT_CANCELED;
    goto error;
  }

  length = (s32)TRUNC(fileInfo->offset + card->sectorSize, card->sectorSize) - fileInfo->offset;
  fileInfo->length -= length;
  if (fileInfo->length <= 0) {
    goto error;
  }

  fat = __CARDGetFatBlock(card);
  fileInfo->offset += length;
  fileInfo->iBlock = fat[fileInfo->iBlock];
  if (!CARDIsValidBlockNo(card, fileInfo->iBlock)) {
    result = CARD_RESULT_BROKEN;
    goto error;
  }

#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
  ASSERT(OFFSET(fileInfo->length, CARD_SEG_SIZE) == 0);
  ASSERT(OFFSET(fileInfo->offset, card->sectorSize) == 0);
#endif
  result = __CARDRead(chan, card->sectorSize * (u32)fileInfo->iBlock,
                      (fileInfo->length < card->sectorSize) ? fileInfo->length : card->sectorSize,
                      card->buffer, ReadCallback);
  if (result < 0) {
    goto error;
  }

  return;

error:
  callback = card->apiCallback;
  card->apiCallback = NULL;
  __CARDPutControlBlock(card, result);
#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
#line 214 // ASSERT below must report line 214 (debug builds); recompute on edit
  ASSERT(callback);
#endif
  callback(chan, result);
}

s32 CARDReadAsync(CARDFileInfo* fileInfo, void* buf, s32 length, s32 offset,
                  CARDCallback callback) {
  CARDControl* card;
  s32 result;
  CARDDir* dir;
  CARDDir* ent;
#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
#line 251 // ASSERT below must report line 251 (debug builds); recompute on edit
  ASSERT(buf && OFFSET(buf, 32) == 0);
  ASSERT(OFFSET(offset, CARD_SEG_SIZE) == 0);
  ASSERT(0 < length && OFFSET(length, CARD_SEG_SIZE) == 0);
#endif

  if (OFFSET(offset, CARD_SEG_SIZE) != 0 || OFFSET(length, CARD_SEG_SIZE) != 0) {
    return CARD_RESULT_FATAL_ERROR;
  }
  result = __CARDSeek(fileInfo, length, offset, &card);
  if (result < 0) {
    return result;
  }

  dir = __CARDGetDirBlock(card);
  ent = &dir[fileInfo->fileNo];
#if SDK_VERSION <= SDK_VERSION_DOLPHIN_2003_02
  result = __CARDAccess(card, ent);
  if (result == CARD_RESULT_NOPERM) {
    result = __CARDIsWritable(ent);
  }
#else
  result = __CARDIsReadable(card, ent);
#endif
  if (result < 0) {
    return __CARDPutControlBlock(card, result);
  }

  DCInvalidateRange(buf, (u32)length);
  card->apiCallback = callback ? callback : __CARDDefaultApiCallback;

  offset = (s32)OFFSET(fileInfo->offset, card->sectorSize);
  length = (length < card->sectorSize - offset) ? length : card->sectorSize - offset;
  result = __CARDRead(fileInfo->chan, card->sectorSize * (u32)fileInfo->iBlock + offset, length,
                      buf, ReadCallback);
  if (result < 0) {
    __CARDPutControlBlock(card, result);
  }
  return result;
}

#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
s32 CARDRead(CARDFileInfo* fileInfo, void* buf, s32 length, s32 offset) {
  s32 result;
  result = CARDReadAsync(fileInfo, buf, length, offset, __CARDSyncCallback);
  if (result < 0) {
    return result;
  }

  return __CARDSync(fileInfo->chan);
}

#line 333
s32 CARDCancel(CARDFileInfo* fileInfo) {
  BOOL enabled;
  s32 result;
  CARDControl* card;

  ASSERT(0 <= fileInfo->chan && fileInfo->chan < 2);
  ASSERT(0 <= fileInfo->fileNo && fileInfo->fileNo < CARD_MAX_FILE);

  enabled = OSDisableInterrupts();
  card = &__CARDBlock[fileInfo->chan];
  result = CARD_RESULT_READY;
  if (!card->attached) {
    result = CARD_RESULT_NOCARD;
  } else if (card->result == CARD_RESULT_BUSY && card->fileInfo == fileInfo) {
    fileInfo->length = -1;
    result = CARD_RESULT_CANCELED;
  }
  OSRestoreInterrupts(enabled);
  return result;
}
#endif
