import { useEffect, useMemo, useState } from 'react'
import { Building2, Check, LogOut, Search, Shield, Trash2, UserPlus, Users } from 'lucide-react'
import { Button } from '../components/ui/Button'
import { adminService, type StaffUser } from '../services/adminService'

const SERVICE_POINTS = [
  'Kontinkangas service point',
  'Linnanmaa service point',
] as const

type PortalTab = 'staff' | 'admins'

interface SuperAdminPageProps {
  user: { name: string; email: string; uni_role?: string } | null
  onLogout: () => void
}

export function SuperAdminPage({ user, onLogout }: SuperAdminPageProps) {
  const [tab, setTab] = useState<PortalTab>('staff')
  const [staffUsers, setStaffUsers] = useState<StaffUser[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  const [staffQuery, setStaffQuery] = useState('')
  const [adminQuery, setAdminQuery] = useState('')

  // user_id → selected service point (for assign flow)
  const [selected, setSelected] = useState<Record<string, string>>({})

  const loadStaff = async () => {
    try {
      setLoading(true)
      setError(null)
      const data = await adminService.fetchAllStaffUsers()
      setStaffUsers(data)
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load staff users.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadStaff()
  }, [])

  const notAdmins = useMemo(
    () => staffUsers.filter((s) => s.uni_role !== 'admin' && s.uni_role !== 'super_admin'),
    [staffUsers]
  )

  const currentAdmins = useMemo(
    () => staffUsers.filter((s) => s.uni_role === 'admin'),
    [staffUsers]
  )

  const filteredStaff = useMemo(() => {
    const q = staffQuery.trim().toLowerCase()
    if (!q) return notAdmins
    return notAdmins.filter(
      (s) =>
        s.full_name?.toLowerCase().includes(q) ||
        s.email?.toLowerCase().includes(q)
    )
  }, [notAdmins, staffQuery])

  const filteredAdmins = useMemo(() => {
    const q = adminQuery.trim().toLowerCase()
    if (!q) return currentAdmins
    return currentAdmins.filter(
      (s) =>
        s.full_name?.toLowerCase().includes(q) ||
        s.email?.toLowerCase().includes(q) ||
        s.service_point?.toLowerCase().includes(q)
    )
  }, [currentAdmins, adminQuery])

  const selectedCount = Object.keys(selected).length

  const toggleSelect = (id: string) => {
    setSelected((prev) => {
      const next = { ...prev }
      if (id in next) {
        delete next[id]
      } else {
        next[id] = ''
      }
      return next
    })
  }

  const setServicePoint = (id: string, point: string) => {
    setSelected((prev) => ({ ...prev, [id]: point }))
  }

  const handleAssign = async () => {
    const entries = Object.entries(selected)
    if (entries.length === 0) return

    const missing = entries.filter(([, point]) => !point)
    if (missing.length > 0) {
      setError('Select a service point for every selected staff member.')
      return
    }

    try {
      setSaving(true)
      setError(null)
      setSuccess(null)

      await adminService.assignAdminRole(
        entries.map(([user_id, service_point]) => {
          const person = staffUsers.find((s) => s.id === user_id)
          return {
            user_id,
            email: person?.email ?? '',
            service_point,
          }
        })
      )

      setSelected({})
      setSuccess(`${entries.length} staff member(s) assigned as admin.`)
      await loadStaff()
      setTab('admins')
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to assign admins.')
    } finally {
      setSaving(false)
    }
  }

  const handleRemoveAdmin = async (admin: StaffUser) => {
    if (!confirm(`Remove admin access for ${admin.full_name || admin.email}?`)) return

    try {
      setSaving(true)
      setError(null)
      setSuccess(null)
      await adminService.updateAdminRole({
        user_id: admin.id,
        uni_role: 'user',
        service_point: null,
      })
      setSuccess(`${admin.full_name || admin.email} is no longer an admin.`)
      await loadStaff()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to update admin.')
    } finally {
      setSaving(false)
    }
  }

  const handleChangeLocation = async (admin: StaffUser, service_point: string) => {
    try {
      setSaving(true)
      setError(null)
      await adminService.updateAdminRole({
        user_id: admin.id,
        uni_role: 'admin',
        service_point,
      })
      setSuccess('Service point updated.')
      await loadStaff()
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to update service point.')
    } finally {
      setSaving(false)
    }
  }

  const initials = (name?: string, email?: string) => {
    if (name?.trim()) {
      return name
        .split(' ')
        .map((p) => p[0])
        .join('')
        .slice(0, 2)
        .toUpperCase()
    }
    return (email || '?').slice(0, 2).toUpperCase()
  }

  return (
    <div className="min-h-screen bg-[#F4F5F7] text-[#0E0D0B]">
      {/* Top bar */}
      <header className="border-b border-[#E5E7EB] bg-white px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#0E0D0B] text-[#FAF6EC]">
            <Shield size={16} />
          </div>
          <div>
            <div className="text-sm font-bold">Super Admin Portal</div>
            <div className="font-mono text-[10px] uppercase tracking-widest text-[#6B7280]">
              Findory · Staff management
            </div>
          </div>
        </div>

        <div className="flex items-center gap-4">
          <div className="text-right hidden sm:block">
            <div className="text-sm font-semibold">{user?.name}</div>
            <div className="font-mono text-[11px] text-[#6B7280]">{user?.email}</div>
          </div>
          <button
            type="button"
            onClick={onLogout}
            className="flex items-center gap-2 rounded-lg border border-[#E5E7EB] bg-white px-3 py-2 text-sm text-[#6B7280] hover:border-[#D93B2B] hover:text-[#D93B2B] transition-colors"
          >
            <LogOut size={14} />
            Sign out
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-8">
        <div className="mb-6">
          <h1 className="text-3xl font-black" style={{ fontFamily: 'Fraunces, serif' }}>
            Assign Admins
          </h1>
          <p className="mt-1 text-sm text-[#6B7280]">
            Manage staff members and assign them as administrators for campus service points.
          </p>
        </div>

        {/* Tabs */}
        <div className="mb-6 flex gap-6 border-b border-[#E5E7EB]">
          <button
            type="button"
            onClick={() => setTab('staff')}
            className={`flex items-center gap-2 border-b-2 pb-3 text-sm font-medium transition-colors ${
              tab === 'staff'
                ? 'border-[#0E0D0B] text-[#0E0D0B]'
                : 'border-transparent text-[#6B7280] hover:text-[#0E0D0B]'
            }`}
          >
            <Users size={15} /> Staff members
          </button>
          <button
            type="button"
            onClick={() => setTab('admins')}
            className={`flex items-center gap-2 border-b-2 pb-3 text-sm font-medium transition-colors ${
              tab === 'admins'
                ? 'border-[#0E0D0B] text-[#0E0D0B]'
                : 'border-transparent text-[#6B7280] hover:text-[#0E0D0B]'
            }`}
          >
            <Shield size={15} /> Current admins
            <span className="rounded-full bg-[#E5E7EB] px-2 py-0.5 font-mono text-[10px]">
              {currentAdmins.length}
            </span>
          </button>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-[#D93B2B]/30 bg-[#D93B2B]/10 px-4 py-3 text-sm text-[#D93B2B]">
            {error}
          </div>
        )}
        {success && (
          <div className="mb-4 rounded-lg border border-[#06C167]/30 bg-[#06C167]/10 px-4 py-3 text-sm text-[#0E0D0B]">
            {success}
          </div>
        )}

        {loading ? (
          <div className="rounded-xl border border-[#E5E7EB] bg-white px-6 py-16 text-center font-mono text-xs uppercase tracking-widest text-[#6B7280]">
            Loading staff…
          </div>
        ) : tab === 'staff' ? (
          <div className="rounded-xl border border-[#E5E7EB] bg-white">
            <div className="flex flex-col gap-3 border-b border-[#E5E7EB] px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="font-semibold">Staff Members</h2>
                  <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-700">
                    Not admins
                  </span>
                </div>
                <p className="text-xs text-[#6B7280]">
                  Select staff and assign a service point before promoting them.
                </p>
              </div>
              <div className="relative w-full sm:w-64">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-[#9CA3AF]" />
                <input
                  value={staffQuery}
                  onChange={(e) => setStaffQuery(e.target.value)}
                  placeholder="Search by name or email…"
                  className="h-9 w-full rounded-lg border border-[#E5E7EB] bg-white pl-9 pr-3 text-sm outline-none focus:ring-2 focus:ring-[#0E0D0B]/20"
                />
              </div>
            </div>

            <div className="divide-y divide-[#E5E7EB]">
              {filteredStaff.length === 0 ? (
                <div className="px-5 py-12 text-center text-sm text-[#6B7280]">
                  No staff members to assign.
                </div>
              ) : (
                filteredStaff.map((person) => {
                  const isChecked = person.id in selected
                  return (
                    <div
                      key={person.id}
                      className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <label className="flex cursor-pointer items-center gap-3 min-w-0">
                        <input
                          type="checkbox"
                          checked={isChecked}
                          onChange={() => toggleSelect(person.id)}
                          className="h-4 w-4 accent-[#0E0D0B]"
                        />
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#EEF2FF] text-xs font-bold text-[#4338CA]">
                          {initials(person.full_name, person.email)}
                        </div>
                        <div className="min-w-0">
                          <div className="truncate text-sm font-semibold">
                            {person.full_name || 'Unnamed'}
                          </div>
                          <div className="truncate font-mono text-[11px] text-[#6B7280]">
                            {person.email}
                          </div>
                        </div>
                      </label>

                      <div className="sm:w-72">
                        <select
                          value={selected[person.id] ?? ''}
                          disabled={!isChecked}
                          onChange={(e) => setServicePoint(person.id, e.target.value)}
                          className="h-9 w-full rounded-lg border border-[#E5E7EB] bg-white px-3 text-sm disabled:bg-[#F9FAFB] disabled:text-[#9CA3AF]"
                        >
                          <option value="">Select service point</option>
                          {SERVICE_POINTS.map((point) => (
                            <option key={point} value={point}>
                              {point}
                            </option>
                          ))}
                        </select>
                        {isChecked && selected[person.id] && (
                          <p className="mt-1 flex items-center gap-1 text-[11px] text-[#06C167]">
                            <Check size={12} /> Will be added as admin
                          </p>
                        )}
                        {isChecked && !selected[person.id] && (
                          <p className="mt-1 text-[11px] text-[#6B7280]">
                            Select a service point to continue.
                          </p>
                        )}
                      </div>
                    </div>
                  )
                })
              )}
            </div>

            <div className="flex flex-col gap-3 border-t border-[#E5E7EB] bg-[#FAFBFC] px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="text-sm text-[#6B7280]">
                <span className="font-semibold text-[#0E0D0B]">{selectedCount}</span> staff
                member{selectedCount === 1 ? '' : 's'} selected
              </div>
              <Button
                onClick={handleAssign}
                disabled={saving || selectedCount === 0}
                className="gap-2"
              >
                <UserPlus size={14} />
                {saving ? 'Assigning…' : `Assign selected (${selectedCount}) as admins`}
              </Button>
            </div>
          </div>
        ) : (
          <div className="rounded-xl border border-[#E5E7EB] bg-white overflow-hidden">
            <div className="flex flex-col gap-3 border-b border-[#E5E7EB] px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="font-semibold">Current Admins</h2>
                <p className="text-xs text-[#6B7280]">
                  Campus admins can manage drop-off and handover at their service point.
                </p>
              </div>
              <div className="relative w-full sm:w-64">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-[#9CA3AF]" />
                <input
                  value={adminQuery}
                  onChange={(e) => setAdminQuery(e.target.value)}
                  placeholder="Search admins…"
                  className="h-9 w-full rounded-lg border border-[#E5E7EB] bg-white pl-9 pr-3 text-sm outline-none focus:ring-2 focus:ring-[#0E0D0B]/20"
                />
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead className="bg-[#F9FAFB] font-mono text-[10px] uppercase tracking-widest text-[#6B7280]">
                  <tr>
                    <th className="px-5 py-3 font-medium">Admin</th>
                    <th className="px-5 py-3 font-medium">Email</th>
                    <th className="px-5 py-3 font-medium">Service point</th>
                    <th className="px-5 py-3 font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5E7EB]">
                  {filteredAdmins.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="px-5 py-12 text-center text-[#6B7280]">
                        No campus admins yet.
                      </td>
                    </tr>
                  ) : (
                    filteredAdmins.map((admin) => (
                      <tr key={admin.id} className="hover:bg-[#FAFBFC]">
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-3">
                            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#ECFDF5] text-[10px] font-bold text-[#047857]">
                              {initials(admin.full_name, admin.email)}
                            </div>
                            <span className="font-medium">{admin.full_name || '—'}</span>
                          </div>
                        </td>
                        <td className="px-5 py-3 font-mono text-[12px] text-[#6B7280]">
                          {admin.email}
                        </td>
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-2">
                            <Building2 size={13} className="text-[#9CA3AF]" />
                            <select
                              value={admin.service_point || ''}
                              disabled={saving}
                              onChange={(e) => handleChangeLocation(admin, e.target.value)}
                              className="h-8 rounded-md border border-[#E5E7EB] bg-white px-2 text-xs"
                            >
                              <option value="" disabled>
                                Select…
                              </option>
                              {SERVICE_POINTS.map((point) => (
                                <option key={point} value={point}>
                                  {point}
                                </option>
                              ))}
                            </select>
                          </div>
                        </td>
                        <td className="px-5 py-3">
                          <button
                            type="button"
                            disabled={saving}
                            onClick={() => handleRemoveAdmin(admin)}
                            className="inline-flex items-center gap-1 rounded-md px-2 py-1.5 text-xs text-[#D93B2B] hover:bg-[#D93B2B]/10"
                          >
                            <Trash2 size={13} /> Remove
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        <p className="mt-6 text-xs text-[#6B7280]">
          Note: Each campus admin is tied to one service point. They will only see claims and
          items for that location.
        </p>
      </main>
    </div>
  )
}