import {expect,it} from 'vitest'
import {blank} from './model'
import {readPresets} from './presets'

it('ignores damaged entries without discarding valid presets',()=>{
  expect(readPresets('{')).toEqual({})
  const saved=readPresets(JSON.stringify({bad:null,old:blank(),new:{...blank(),natural:true}}))
  expect(Object.keys(saved)).toEqual(['old','new'])
  expect(saved.old).not.toHaveProperty('scenes')
  expect(saved.old).not.toHaveProperty('natural')
  expect(saved.new.natural).toBe(true)
})
