import {readFile} from 'node:fs/promises'
import {pathToFileURL} from 'node:url'

export async function install({token,apply=false,request=fetch}) {
  if(!token) throw Error('Missing JT_LINE_TOKEN')
  const data=JSON.parse(await readFile(new URL('menu.json',import.meta.url)))
  const png=await readFile(new URL('satuek.png',import.meta.url))
  const call=async(path,body,allowMissing=false)=>{
    const image=Buffer.isBuffer(body)
    const host=image?'api-data.line.me':'api.line.me'
    const response=await request('https://'+host+'/v2/bot/'+path,{
      method:body===undefined?'GET':'POST',redirect:'error',signal:AbortSignal.timeout(15000),
      headers:{Authorization:'Bearer '+token,'Content-Type':image?'image/png':'application/json'},
      body:image?body:JSON.stringify(body)
    })
    if(allowMissing && response.status===404)return null
    if(!response.ok)throw Error(path+' HTTP '+response.status)
    return JSON.parse(await response.text()||'{}')
  }
  const bot=await call('info')
  if(bot.basicId!=='@699pewdz')throw Error('Wrong OA')
  const previous=await call('user/all/richmenu',undefined,true)
  const webhook=await call('channel/webhook/endpoint',undefined,true)
  const status={account:bot.basicId,defaultMenu:previous?.richMenuId,webhookActive:webhook?.active||false}
  await call('richmenu/validate',data)
  if(!apply)return status
  if(previous)throw Error('Existing default menu preserved')
  const {richMenuId}=await call('richmenu',data)
  if(!/^richmenu-[a-f0-9]+$/.test(richMenuId))throw Error('Invalid menu ID')
  await call('richmenu/'+richMenuId+'/content',png)
  if(await call('user/all/richmenu',undefined,true))throw Error('Default menu changed')
  await call('user/all/richmenu/'+richMenuId,{})
  const check=await call('user/all/richmenu')
  if(check.richMenuId!==richMenuId)throw Error('Check default menu')
  return {...status,defaultMenu:richMenuId}
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  console.log(await install({token:process.env.JT_LINE_TOKEN,apply:process.argv.includes('--apply')}))
