import { useDeferredValue, useState } from 'react'
import { KeyRound, MonitorSmartphone, Plus, RefreshCw } from 'lucide-react'
import { Button } from '@astryxdesign/core/Button'
import { Divider } from '@astryxdesign/core/Divider'
import { EmptyState } from '@astryxdesign/core/EmptyState'
import { Icon } from '@astryxdesign/core/Icon'
import { HStack, VStack } from '@astryxdesign/core/Layout'
import {
  SegmentedControl,
  SegmentedControlItem,
} from '@astryxdesign/core/SegmentedControl'
import { Table } from '@astryxdesign/core/Table'
import type { TableColumn } from '@astryxdesign/core/Table'
import { Heading, Text } from '@astryxdesign/core/Text'
import { TextInput } from '@astryxdesign/core/TextInput'
import { useToast } from '@astryxdesign/core/Toast'

import { api } from '../api/client'
import type { ActivationCode, CodeStatus } from '../api/types'
import { CopyButton } from '../components/CopyButton'
import { CreateCodesDialog } from '../components/CreateCodesDialog'
import { ErrorBanner, PageLoading } from '../components/PageState'
import { CodeStatusIndicator, OnlineStatusIndicator } from '../components/StatusIndicators'
import { usePolling } from '../hooks/usePolling'
import { formatDate, formatRelative } from '../utils/format'

type FilterStatus = 'all' | CodeStatus | 'expired'
type CodeRow = ActivationCode & Record<string, unknown>

function countLabel(label: string, count: number) {
  return `${label} ${count}`
}

export function ActivationCodesPage() {
  const showToast = useToast()
  const { data, isLoading, isRefreshing, error, refresh } =
    usePolling<ActivationCode[]>('/admin/activation-codes', 15_000)
  const [search, setSearch] = useState('')
  const deferredSearch = useDeferredValue(search)
  const [statusFilter, setStatusFilter] = useState<FilterStatus>('all')
  const [showCreate, setShowCreate] = useState(false)
  const [statusBusyId, setStatusBusyId] = useState<number | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const codes = data ?? []
  const keyword = deferredSearch.trim().toLowerCase()
  const filtered = codes.filter((code) => {
    const matchesStatus =
      statusFilter === 'all'
        ? true
        : statusFilter === 'expired'
          ? code.is_expired
          : !code.is_expired && code.status === statusFilter
    if (!matchesStatus) return false
    if (!keyword) return true
    return (
      code.code.toLowerCase().includes(keyword) ||
      (code.note ?? '').toLowerCase().includes(keyword) ||
      (code.bound_device?.machine_id ?? '').toLowerCase().includes(keyword) ||
      (code.bound_device?.machine_name ?? '').toLowerCase().includes(keyword)
    )
  })

  const counts = {
    all: codes.length,
    available: codes.filter((code) => !code.is_expired && code.status === 'available').length,
    bound: codes.filter((code) => !code.is_expired && code.status === 'bound').length,
    disabled: codes.filter((code) => !code.is_expired && code.status === 'disabled').length,
    expired: codes.filter((code) => code.is_expired).length,
  }

  const changeStatus = async (code: ActivationCode, status: 'available' | 'disabled') => {
    setStatusBusyId(code.id)
    setActionError(null)
    try {
      await api.setCodeStatus(code.id, status)
      const hasRevocations = (code.revoked_devices ?? []).length > 0
      showToast({
        body:
          status === 'disabled'
            ? `${code.code} 已停用`
            : hasRevocations
              ? `${code.code} 已启用；原设备限制请到设备页解除`
              : `${code.code} 已启用`,
        uniqueID: `code-status-${code.id}-${Date.now()}`,
      })
      await refresh()
    } catch (caught) {
      setActionError(
        caught instanceof Error ? caught.message : '激活码状态修改失败，请稍后重试',
      )
    } finally {
      setStatusBusyId(null)
    }
  }

  const columns: TableColumn<CodeRow>[] = [
    {
      key: 'code',
      header: '激活码',
      renderCell: (code) => (
        <HStack gap={1.5} vAlign="center">
          <Icon icon={KeyRound} size="sm" color="secondary" />
          <Text type="code">{code.code}</Text>
        </HStack>
      ),
    },
    {
      key: 'status',
      header: '状态',
      renderCell: (code) => (
        <CodeStatusIndicator status={code.status} isExpired={code.is_expired} />
      ),
    },
    {
      key: 'expiry',
      header: '有效期',
      renderCell: (code) => (
        <Text type="supporting" color="secondary">
          {code.expires_at ? `${formatDate(code.expires_at)} 到期` : '永久有效'}
        </Text>
      ),
    },
    {
      key: 'device',
      header: '绑定设备',
      renderCell: (code) =>
        code.bound_device ? (
          <VStack gap={0.5}>
            <Text type="body">{code.bound_device.machine_name}</Text>
            <HStack gap={2} vAlign="center">
              <Text type="code" color="secondary">
                {code.bound_device.machine_id}
              </Text>
              <OnlineStatusIndicator online={code.bound_device.is_online} />
            </HStack>
          </VStack>
        ) : (
          <Text type="supporting" color="secondary">
            尚未绑定
          </Text>
        ),
    },
    {
      key: 'last_seen',
      header: '最近在线',
      renderCell: (code) =>
        code.bound_device ? (
          <Text
            type="supporting"
            color="secondary"
          >
            {formatRelative(code.bound_device.last_seen_at)}
          </Text>
        ) : (
          <Text type="supporting" color="secondary">
            —
          </Text>
        ),
    },
    {
      key: 'note',
      header: '备注',
      renderCell: (code) => (
        <Text type="supporting" color="secondary" maxLines={2}>
          {code.note || '无备注'}
        </Text>
      ),
    },
    {
      key: 'created_at',
      header: '创建时间',
      renderCell: (code) => (
        <Text
          type="supporting"
          color="secondary"
        >
          {formatRelative(code.created_at)}
        </Text>
      ),
    },
    {
      key: 'actions',
      header: '操作',
      align: 'end',
      renderCell: (code) => (
        <HStack gap={1} hAlign="end" wrap="wrap">
          <CopyButton value={code.code} label="复制" />
          {code.status === 'available' ? (
            <Button
              label="停用"
              variant="destructive"
              size="sm"
              isLoading={statusBusyId === code.id}
              isDisabled={statusBusyId !== null && statusBusyId !== code.id}
              onClick={() => void changeStatus(code, 'disabled')}
            />
          ) : null}
          {code.status === 'disabled' ? (
            <Button
              label="启用"
              variant="secondary"
              size="sm"
              isLoading={statusBusyId === code.id}
              isDisabled={statusBusyId !== null && statusBusyId !== code.id}
              onClick={() => void changeStatus(code, 'available')}
            />
          ) : null}
        </HStack>
      ),
    },
  ]

  if (isLoading && !data) return <PageLoading label="正在加载激活码" />

  return (
    <VStack gap={5}>
      <HStack hAlign="between" vAlign="center" gap={3} wrap="wrap">
        <HStack gap={4} wrap="wrap">
          <VStack gap={0.5}>
            <Text type="supporting" color="secondary">
              激活码池
            </Text>
            <Heading level={2}>{counts.all}</Heading>
          </VStack>
          <Divider orientation="vertical" />
          <VStack gap={0.5}>
            <Text type="supporting" color="secondary">
              待分配
            </Text>
            <Heading level={2}>{counts.available}</Heading>
          </VStack>
          <VStack gap={0.5}>
            <Text type="supporting" color="secondary">
              已占线
            </Text>
            <Heading level={2}>{counts.bound}</Heading>
          </VStack>
          <VStack gap={0.5}>
            <Text type="supporting" color="secondary">
              已停用
            </Text>
            <Heading level={2}>{counts.disabled}</Heading>
          </VStack>
          <VStack gap={0.5}>
            <Text type="supporting" color="secondary">
              已过期
            </Text>
            <Heading level={2}>{counts.expired}</Heading>
          </VStack>
        </HStack>
        <HStack gap={2}>
          <Button
            label="刷新"
            variant="secondary"
            icon={<Icon icon={RefreshCw} size="sm" />}
            isLoading={isRefreshing}
            onClick={refresh}
          />
          <Button
            label="新增激活码"
            variant="primary"
            icon={<Icon icon={Plus} size="sm" />}
            onClick={() => setShowCreate(true)}
          />
        </HStack>
      </HStack>

      {error ? (
        <ErrorBanner title="激活码列表加载失败" message={error} onRetry={refresh} />
      ) : null}
      {actionError ? (
        <ErrorBanner title="激活码操作失败" message={actionError} />
      ) : null}

      <HStack hAlign="between" vAlign="center" gap={3} wrap="wrap">
        <SegmentedControl
          label="按状态筛选"
          value={statusFilter}
          onChange={(value) => setStatusFilter(value as FilterStatus)}
        >
          <SegmentedControlItem value="all" label={countLabel('全部', counts.all)} />
          <SegmentedControlItem
            value="available"
            label={countLabel('待分配', counts.available)}
          />
          <SegmentedControlItem value="bound" label={countLabel('已占线', counts.bound)} />
          <SegmentedControlItem
            value="disabled"
            label={countLabel('已停用', counts.disabled)}
          />
          <SegmentedControlItem
            value="expired"
            label={countLabel('已过期', counts.expired)}
          />
        </SegmentedControl>
        <TextInput
          label="搜索激活码"
          isLabelHidden
          value={search}
          onChange={setSearch}
          placeholder="搜索激活码、备注或设备"
          startIcon="search"
          width={320}
        />
      </HStack>

      <Table
        data={filtered as CodeRow[]}
        columns={columns}
        idKey="id"
        density="balanced"
        hasHover
        emptyState={
          <EmptyState
            title={codes.length ? '没有匹配的激活码' : '还没有激活码'}
            description={
              codes.length
                ? '尝试更换筛选条件或搜索关键词。'
                : '创建第一批激活码，客户端首次激活时会自动完成设备绑定。'
            }
            icon={<Icon icon={KeyRound} size="lg" />}
            actions={
              codes.length ? (
                <Button
                  label="清除筛选"
                  variant="secondary"
                  onClick={() => {
                    setSearch('')
                    setStatusFilter('all')
                  }}
                />
              ) : (
                <Button
                  label="新增激活码"
                  variant="primary"
                  icon={<Icon icon={Plus} size="sm" />}
                  onClick={() => setShowCreate(true)}
                />
              )
            }
          />
        }
      />

      <HStack hAlign="between" gap={3} wrap="wrap">
        <Text type="supporting" color="secondary">
          显示 {filtered.length} / {codes.length} 枚激活码
        </Text>
        <HStack gap={1.5} vAlign="center">
          <Icon icon={MonitorSmartphone} size="sm" color="secondary" />
          <Text type="supporting" color="secondary">
            每 15 秒自动同步
          </Text>
        </HStack>
      </HStack>

      {showCreate ? (
        <CreateCodesDialog
          onClose={() => setShowCreate(false)}
          onCreated={() => void refresh()}
        />
      ) : null}
    </VStack>
  )
}
