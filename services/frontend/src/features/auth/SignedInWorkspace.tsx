import { useCallback, useEffect, useState } from 'react'
import { AccountManagement } from '../management/AccountManagement'
import { RoleManagement } from '../management/RoleManagement'
import { AccountSettings } from './AccountSettings'
import { getManagedAccounts, getRolePage, type AccountState } from './api'

type Page = 'profile' | 'security' | 'administration' | 'roles'
type Props = {
  account: Extract<AccountState, { kind: 'signed-in' }>
  refresh: () => Promise<void>
  refreshAfterGrant: () => Promise<void>
  onSecurityChangeComplete: (action: 'enabled' | 'removed', first?: boolean) => Promise<void>
  recoveryCodesVisible: boolean
  onRecoveryCodesVisibilityChange: (visible: boolean) => void
}

export function SignedInWorkspace({ account, refresh, refreshAfterGrant, onSecurityChangeComplete, recoveryCodesVisible, onRecoveryCodesVisibilityChange }: Props) {
  const [page, setPage] = useState<Page>('profile')
  const [canManage, setCanManage] = useState(false)
  const [canManageRoles, setCanManageRoles] = useState(false)
  const [accessMessage, setAccessMessage] = useState('')

  useEffect(() => {
    let active = true
    getManagedAccounts().then((result) => {
      if (active) setCanManage(result.status === 200)
    }).catch(() => { if (active) setCanManage(false) })
    return () => { active = false }
  }, [account.user.id])

  useEffect(() => {
    let active = true
    getRolePage().then((result) => { if (active) setCanManageRoles(result.status === 200) })
      .catch(() => { if (active) setCanManageRoles(false) })
    return () => { active = false }
  }, [account.user.id])

  const roleAccessDenied = useCallback(() => {
    setCanManageRoles(false)
    setPage('profile')
    setAccessMessage('Role management is no longer available for this session.')
  }, [])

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
        {canManageRoles && <button type="button" aria-current={page === 'roles' ? 'page' : undefined} disabled={recoveryCodesVisible} onClick={() => navigate('roles')}>Manage roles</button>}
      </nav>
      {accessMessage && <p role="alert">{accessMessage}</p>}
      <div hidden={page === 'administration' || page === 'roles'}>
        <AccountSettings account={account} refresh={refresh} onSecurityChangeComplete={onSecurityChangeComplete} view={page === 'security' ? 'security' : 'profile'} onRecoveryCodesVisibilityChange={onRecoveryCodesVisibilityChange} />
      </div>
      {page === 'administration' && canManage && <AccountManagement currentUserId={account.user.id} onAccessDenied={accessDenied} />}
      {page === 'roles' && canManageRoles && <RoleManagement currentUserId={account.user.id} onAccessDenied={roleAccessDenied} refreshSession={refreshAfterGrant} />}
    </>
  )
}
