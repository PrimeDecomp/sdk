#include <SDKVersion.h>
#include <dolphin/card.h>
#include <dolphin/dsp.h>
#include <dolphin/dvd.h>
#include <dolphin/os.h>

#include <dolphin/CARDPriv.h>

u16* __CARDGetFatBlock(CARDControl* card) {
#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
#line 57 // ASSERT below must report line 57 (debug builds); recompute on edit
  ASSERT(card->currentFat);
#endif
  return card->currentFat;
}

static void WriteCallback(s32 chan, s32 result) {
  CARDControl* card;
  CARDCallback callback;
  u16* fat0;
  u16* fat1;

  card = &__CARDBlock[chan];
  if (result >= 0) {
    fat0 = (u16*)((u8*)card->workArea + 3 * CARD_SYSTEM_BLOCK_SIZE);
    fat1 = (u16*)((u8*)card->workArea + 4 * CARD_SYSTEM_BLOCK_SIZE);
#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
#line 88 // ASSERT below must report line 88 (debug builds); recompute on edit
    ASSERT(card->currentFat);
#endif
    if (card->currentFat == fat0) {
      card->currentFat = fat1;
      memcpy(fat1, fat0, CARD_SYSTEM_BLOCK_SIZE);
    } else {
#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
#line 113 // ASSERT below must report line 113 (debug builds); recompute on edit
      ASSERT(card->currentFat == fat1);
#endif
      card->currentFat = fat0;
      memcpy(fat0, fat1, CARD_SYSTEM_BLOCK_SIZE);
    }
  }

  if (card->apiCallback == NULL) {
    __CARDPutControlBlock(card, result);
  }

  callback = card->eraseCallback;
  if (callback) {
    card->eraseCallback = NULL;
    callback(chan, result);
  }
}

static void EraseCallback(s32 chan, s32 result) {
  CARDControl* card;
  CARDCallback callback;
#if SDK_VERSION <= SDK_VERSION_DOLPHIN_2003_02
  u32 temp[2]; /* this compiler sucks */
#endif
  u16* fat;
  u32 addr;

  card = &__CARDBlock[chan];
  if (result < 0) {
    goto error;
  }

  fat = __CARDGetFatBlock(card);
  addr = ((u32)fat - (u32)card->workArea) / CARD_SYSTEM_BLOCK_SIZE * card->sectorSize;
  result = __CARDWrite(chan, addr, CARD_SYSTEM_BLOCK_SIZE, fat, WriteCallback);
  if (result < 0) {
    goto error;
  }

  return;

error:
  if (card->apiCallback == NULL) {
    __CARDPutControlBlock(card, result);
  }
  callback = card->eraseCallback;
  if (callback) {
    card->eraseCallback = NULL;
    callback(chan, result);
  }
}

#line 174
s32 __CARDAllocBlock(s32 chan, u32 cBlock, CARDCallback callback) {
  CARDControl* card;
  u16* fat;
  u16 iBlock;
  u16 startBlock;
  u16 prevBlock;
  u16 count;

#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
  ASSERT(0 < cBlock);
  ASSERT(0 <= chan && chan < 2);
#endif
  card = &__CARDBlock[chan];
  if (!card->attached) {
    return CARD_RESULT_NOCARD;
  }

  fat = __CARDGetFatBlock(card);
  if (fat[CARD_FAT_FREEBLOCKS] < cBlock) {
    return CARD_RESULT_INSSPACE;
  }

  fat[CARD_FAT_FREEBLOCKS] -= cBlock;
  startBlock = 0xFFFF;
  iBlock = fat[CARD_FAT_LASTSLOT];
  count = 0;
  while (0 < cBlock) {
    if (card->cBlock - CARD_NUM_SYSTEM_BLOCK < ++count) {
      return CARD_RESULT_BROKEN;
    }

    iBlock++;
    if (!CARDIsValidBlockNo(card, iBlock)) {
      iBlock = CARD_NUM_SYSTEM_BLOCK;
    }

    if (fat[iBlock] == CARD_FAT_AVAIL) {
      if (startBlock == 0xFFFF) {
        startBlock = iBlock;
      } else {
        fat[prevBlock] = iBlock;
      }
      prevBlock = iBlock;
      fat[iBlock] = 0xFFFF;
      --cBlock;
    }
  }
  fat[CARD_FAT_LASTSLOT] = iBlock;
  card->startBlock = startBlock;

  return __CARDUpdateFatBlock(chan, fat, callback);
}

s32 __CARDFreeBlock(s32 chan, u16 nBlock, CARDCallback callback) {
  CARDControl* card;
  u16* fat;
  u16 nextBlock;

#if SDK_VERSION <= SDK_VERSION_DOLPHIN_2003_02
  card = card = &__CARDBlock[chan];
#else
#line 256 // ASSERT below must report line 256 (debug builds); recompute on edit
  ASSERT(0 <= chan && chan < 2);
  card = &__CARDBlock[chan];
#endif
  if (!card->attached) {
    return CARD_RESULT_NOCARD;
  }

  fat = __CARDGetFatBlock(card);
  while (nBlock != 0xFFFF) {
    if (!CARDIsValidBlockNo(card, nBlock)) {
      return CARD_RESULT_BROKEN;
    }

    nextBlock = fat[nBlock];
    fat[nBlock] = CARD_FAT_AVAIL;
    nBlock = nextBlock;
    ++fat[CARD_FAT_FREEBLOCKS];
  }

  return __CARDUpdateFatBlock(chan, fat, callback);
}

s32 __CARDUpdateFatBlock(s32 chan, u16* fat, CARDCallback callback) {
  CARDControl* card;
  u32 addr;

#if SDK_VERSION >= SDK_VERSION_DOLPHIN_2003_04
#line 298 // ASSERT below must report line 298 (debug builds); recompute on edit
  ASSERT(0 <= chan && chan < 2);
#endif
  card = &__CARDBlock[chan];
  ++fat[CARD_FAT_CHECKCODE];
  __CARDCheckSum(&fat[CARD_FAT_CHECKCODE], CARD_SYSTEM_BLOCK_SIZE - sizeof(u32),
                 &fat[CARD_FAT_CHECKSUM], &fat[CARD_FAT_CHECKSUMINV]);
  DCStoreRange(fat, CARD_SYSTEM_BLOCK_SIZE);
  card->eraseCallback = callback;
  addr = ((u32)fat - (u32)card->workArea) / CARD_SYSTEM_BLOCK_SIZE * card->sectorSize;
  return __CARDEraseSector(chan, addr, EraseCallback);
}
