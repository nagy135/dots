export const rapove = {
  username: 'rapove_novinky',
  accountId: '17841411584586429',
  service: 'Rapove Novinky Publisher',
  archive: 'rapove-novinky',
  youtube: 'UCMRc1toI89knx7W_7IXU_Tg',
  language: 'sk',
  postTags: '#slovensko #politika #satira #novinky #rap',
  reelTags: '#slovensko #rap #humor #politika #spravy',
} as const

export const gFunk = {
  username: 'g_funk_news',
  accountId: '17841459723186984',
  service: 'G-Funk News Publisher',
  archive: 'g-funk-news',
  youtube: 'UCdxDO25UJ-vq33T0KcYuANg',
  language: 'en',
  postTags: '#gfunknews #worldnews #gfunk #hiphop #newsinmusic',
  reelTags: '#gfunknews #gfunk #westcoasthiphop #worldnews #rap',
} as const

export type Channel = typeof rapove | typeof gFunk
