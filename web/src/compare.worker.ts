import { difference, type Input } from './diff'

self.onmessage = (event: MessageEvent<Input>) => self.postMessage(difference(event.data))
