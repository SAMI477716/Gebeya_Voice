// Data shared between screens during one session.
export const state = {
  ref: null,        // crops, markets, units from /api/reference
  me: null,         // { display_name, can_submit }
  voiceBlob: null,  // last recording, kept only in memory so it can be replayed on the review screen
  saved: null,      // the listing that was just saved
};

export const localName = (item) => ({ am: item.am, en: item.en });
