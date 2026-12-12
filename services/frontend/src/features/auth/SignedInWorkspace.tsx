import { useCallback, useEffect, useState } from 'react'
import { AccountManagement } from '../management/AccountManagement'
import { AccountSettings } from './AccountSettings'
import { getManagedAccounts, type AccountState } from './api'

type Page = 'profile' | 'security' | 'administration'
type Props = {
  account: Extract<AccountState, { kind: 'signed-in' }>
  refresh: () => Promise<void>
  recoveryCodesVisible: boolean
  onRecoveryCodesVisibilityChange: (visible: boolean) => void
}

export function SignedInWorkspace({ account, refresh, recoveryCodesVisible, onRecoveryCodesVisibilityChange }: Props) {
  const [page, setPage] = useState<Page>('profile')
  const [canManage, setCanManage] = useState(false)
  const [accessMessage, setAccessMessage] = useState('')

  useEffect(() => {
    let active = true
    getManagedAccounts().then((result) => {
      if (active) setCanManage(result.status === 200)
    }).catch(() => { if (active) setCanManage(false) })
    return () => { active = false }
  }, [account.user.id])

  const accessDenied = useCallback(() => {
    setCanManage(false)
    setPage('profile')
    setAccessMessage('Account management is no longer available for this session.')
  }, [])

  function navigate(next: Page) {
    setAccessMessage('')
    setPage(next)
  }

  return (
    <>
      <p>Signed in as {account.user.display ?? account.user.email ?? 'your account'}.</p>
      <nav className="account-navigation" aria-label="Account sections">
        <button type="button" aria-current={page === 'profile' ? 'page' : undefined} disabled={recoveryCodesVisible} onClick={() => navigate('profile')}>Profile</button>
        <button type="button" aria-current={page === 'security' ? 'page' : undefined} disabled={recoveryCodesVisible} onClick={() => navigate('security')}>Security</button>
        {canManage && <button type="button" aria-current={page === 'administration' ? 'page' : undefined} disabled={recoveryCodesVisible} onClick={() => navigate('administration')}>Manage accounts</button>}
      </nav>
      {accessMessage && <p role="alert">{accessMessage}</p>}
      <div hidden={page === 'administration'}>
        <AccountSettings account={account} refresh={refresh} view={page === 'security' ? 'security' : 'profile'} onRecoveryCodesVisibilityChange={onRecoveryCodesVisibilityChange} />
      </div>
      {page === 'administration' && canManage && <AccountManagement currentUserId={account.user.id} onAccessDenied={accessDenied} />}
    </>
  )
}
