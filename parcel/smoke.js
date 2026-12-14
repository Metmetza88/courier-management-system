import {example} from './public/model.js'
import {Shippop} from './shippop.js'

try {
  if (!process.env.SHIPPOP_SANDBOX_API_KEY?.trim()) {
    console.error('Missing SHIPPOP_SANDBOX_API_KEY')
    process.exit(1)
  }
  const adapter = new Shippop(process.env.SHIPPOP_SANDBOX_API_KEY)
  const rates = await adapter.quote(example)
  if (!rates.length) {
    console.error('No available target courier in Sandbox price response.')
    process.exitCode = 1
  } else {
    console.log('Sandbox /pricelist/ available:',rates.map(r=>r.code).join(', '))
  }
} catch {
  console.error('Sandbox price check failed. Check credentials, network and response contract.')
  process.exitCode = 1
}
