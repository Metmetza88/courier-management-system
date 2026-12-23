export default function config(req,res){
 res.setHeader('Cache-Control','no-store')
 res.json({liffId:process.env.LIFF_ID||null})
}
