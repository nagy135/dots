export const rapove = {
  username: 'rapove_novinky',
  accountId: '17841411584586429',
  service: 'Rapove Novinky Publisher',
  archive: 'rapove-novinky',
  youtube: 'UCMRc1toI89knx7W_7IXU_Tg',
  language: 'sk',
  postTags: '#slovensko #politika #satira #novinky #rap',
  reelTags: '#slovensko #rap #humor #politika #spravy',
  reelTopicCount: 0,
} as const

export const gFunk = {
  username: 'g_funk_news',
  accountId: '17841459723186984',
  service: 'G-Funk News Publisher',
  archive: 'g-funk-news',
  youtube: 'UCdxDO25UJ-vq33T0KcYuANg',
  language: 'en',
  postTags: '#gfunknews #worldnews #gfunk #hiphop #newsinmusic',
  reelTags: '#gfunk #rapnews',
  reelTopicCount: 3,
} as const

export type Channel = typeof rapove | typeof gFunk
