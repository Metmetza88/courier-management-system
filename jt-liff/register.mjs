// Run locally with a short-lived LINE Login channel token, never a Messaging API token.
import {pathToFileURL} from 'node:url'
const endpoint = 'https://jt-satuek-line-menu.vercel.app/'
export async function register(token, request = fetch) {
  if (!token?.trim()) throw Error('Missing JT_LOGIN_ACCESS_TOKEN')
  const apps = 'https://api.line.me/liff/v1/apps'
  const headers = {Authorization:'Bearer '+token.trim(),'Content-Type':'application/json'}
  const call = async options => {
    const response = await request(apps,{headers,redirect:'error',signal:AbortSignal.timeout(15000),...options})
    if (!response.ok) throw Error('LINE API HTTP '+response.status)
    return response.json()
  }
  const {apps:list} = await call({method:'GET'})
  if (!Array.isArray(list)) throw Error('Cannot verify existing apps')
  const existing = list.filter(app=>app.view?.url?.replace(/\/$/,'')===endpoint.slice(0,-1))
  if(existing.length>1) throw Error('Multiple apps already use this endpoint')
  const app = existing[0] ?? await call({method:'POST',body:JSON.stringify({
    view:{type:'full',url:endpoint},description:'J&T Home Satuek',
    scope:['openid'],botPrompt:'none',permanentLinkPattern:'concat'
  })})
  if(!/^\d+-[A-Za-z0-9_-]+$/.test(app.liffId)) throw Error('Unexpected LIFF ID')
  return app.liffId
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href){
  const id=await register(process.env.JT_LOGIN_ACCESS_TOKEN)
  console.log('LIFF_ID='+id+'\nhttps://liff.line.me/'+id)
}
