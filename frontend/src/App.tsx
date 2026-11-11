import { useEffect, useState } from 'react'
import { fetchMe, type UserInfo } from './lib/api'
import { Shell } from './components/Shell'

export default function App() {
  const [user, setUser] = useState<UserInfo | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchMe().then((u) => {
      setUser(u)
      setLoading(false)
    })
  }, [])

  return <Shell user={user} loading={loading} />
}
