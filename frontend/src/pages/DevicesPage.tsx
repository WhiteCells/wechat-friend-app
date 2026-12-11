import { useDeferredValue, useState } from 'react'
import { Cpu, KeyRound, MonitorSmartphone, RefreshCw, Wifi, WifiOff } from 'lucide-react'
import { Button } from '@astryxdesign/core/Button'
import { Card } from '@astryxdesign/core/Card'
import { EmptyState } from '@astryxdesign/core/EmptyState'
import { Grid } from '@astryxdesign/core/Grid'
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
import { useNavigate } from 'react-router-dom'

import type { Device } from '../api/types'
import { AllowDeviceRebindDialog } from '../components/AllowDeviceRebindDialog'
import { CopyButton } from '../components/CopyButton'
import { ErrorBanner, PageLoading } from '../components/PageState'
import { OnlineStatusIndicator } from '../components/StatusIndicators'
import { UnbindDialog } from '../components/UnbindDialog'
import { usePolling } from '../hooks/usePolling'
import { formatDateTime, formatRelative } from '../utils/format'

type OnlineFilter = 'all' | 'online' | 'offline'
type DeviceRow = Device & Record<string, unknown>

export function DevicesPage() {
  const navigate = useNavigate()
  const showToast = useToast()
  const { data, isLoading, isRefreshing, error, refresh } =
    usePolling<Device[]>('/admin/devices', 12_000)
  const [search, setSearch] = useState('')
  const deferredSearch = useDeferredValue(search)
  const [onlineFilter, setOnlineFilter] = useState<OnlineFilter>('all')
  const [unbindTarget, setUnbindTarget] = useState<Device | null>(null)
  const [rebindTarget, setRebindTarget] = useState<Device | null>(null)

  const devices = data ?? []
  const keyword = deferredSearch.trim().toLowerCase()
  const filtered = devices.filter((device) => {
    const matchesStatus =
      onlineFilter === 'all' ||
      (onlineFilter === 'online' ? device.is_online : !device.is_online)
    if (!matchesStatus) return false
    if (!keyword) return true
    return (
      device.machine_name.toLowerCase().includes(keyword) ||
      device.machine_id.toLowerCase().includes(keyword) ||
      (device.os_info ?? '').toLowerCase().includes(keyword) ||
      (device.bound_code?.code ?? '').toLowerCase().includes(keyword) ||
      (device.revoked_codes ?? []).some((revoked) =>
        revoked.code.toLowerCase().includes(keyword),
      )
    )
  })

  const handleRebindAllowed = async (device: Device) => {
    setRebindTarget(null)
    showToast({
      body: `${device.machine_name} 的重新绑定限制已解除`,
      uniqueID: `device-rebind-${device.id}-${Date.now()}`,
    })
    await refresh()
  }

  const onlineCount = devices.filter((device) => device.is_online).length
  const offlineCount = devices.length - onlineCount
  const boundCount = devices.filter((device) => device.bound_code).length

  const columns: TableColumn<DeviceRow>[] = [
    {
      key: 'machine',
      header: '设备',
      renderCell: (device) => (
        <HStack gap={2} vAlign="center">
          <Icon icon={MonitorSmartphone} size="md" color="secondary" />
          <VStack gap={0.5}>
            <Text type="body" weight="semibold">
              {device.machine_name}
            </Text>
            <Text type="code" color="secondary">
              {device.machine_id}
            </Text>
          </VStack>
        </HStack>
      ),
    },
    {
      key: 'status',
      header: '状态',
      renderCell: (device) => <OnlineStatusIndicator online={device.is_online} />,
    },
    {
      key: 'license',
      header: '占线激活码',
      renderCell: (device) => {
        const revoked = device.revoked_codes ?? []
        if (device.bound_code) {
          return (
            <VStack gap={0.5}>
              <HStack gap={1.5} vAlign="center">
                <Icon icon={KeyRound} size="sm" color="secondary" />
                <Text type="code">{device.bound_code.code}</Text>
                <CopyButton value={device.bound_code.code} />
              </HStack>
              <Text type="supporting" color="secondary">
                绑定于 {formatRelative(device.bound_code.bound_at)}
              </Text>
            </VStack>
          )
        }
        if (revoked.length > 0) {
          return (
            <VStack gap={0.5}>
              <Text type="body">未占线 · 原设备受限</Text>
              <Text type="code" color="secondary">
                {revoked[0].code}
                {revoked.length > 1 ? ` +${revoked.length - 1}` : ''}
              </Text>
            </VStack>
          )
        }
        return (
          <Text type="supporting" color="secondary">
            未占线
          </Text>
        )
      },
    },
    {
      key: 'os',
      header: '运行环境',
      renderCell: (device) => (
        <HStack gap={1.5} vAlign="center">
          <Icon icon={Cpu} size="sm" color="secondary" />
          <Text type="supporting" color="secondary" maxLines={2}>
            {device.os_info || '未上报'}
          </Text>
        </HStack>
      ),
    },
    {
      key: 'first_seen',
      header: '首次激活',
      renderCell: (device) => (
        <Text type="supporting" color="secondary">
          {formatRelative(device.first_seen_at)}
        </Text>
      ),
    },
    {
      key: 'last_seen',
      header: '最近在线',
      renderCell: (device) => (
        <VStack gap={0.5}>
          <HStack gap={1.5} vAlign="center">
            <Icon
              icon={device.is_online ? Wifi : WifiOff}
              size="sm"
              color={device.is_online ? 'success' : 'secondary'}
            />
            <Text type="body">{formatRelative(device.last_seen_at)}</Text>
          </HStack>
          <Text type="supporting" color="secondary">
            {formatDateTime(device.last_seen_at)}
          </Text>
        </VStack>
      ),
    },
    {
      key: 'actions',
      header: '操作',
      align: 'end',
      renderCell: (device) => {
        const revoked = device.revoked_codes ?? []
        if (!device.bound_code && revoked.length === 0) {
          return (
            <Text type="supporting" color="secondary">
              —
            </Text>
          )
        }
        return (
          <HStack gap={1} hAlign="end" wrap="wrap">
            {device.bound_code ? (
              <Button
                label="解绑"
                variant="destructive"
                size="sm"
                onClick={() => setUnbindTarget(device)}
              />
            ) : null}
            {revoked.length > 0 ? (
              <Button
                label="解除限制"
                variant="secondary"
                size="sm"
                onClick={() => setRebindTarget(device)}
              />
            ) : null}
          </HStack>
        )
      },
    },
  ]

  if (isLoading && !data) return <PageLoading label="正在加载设备状态" />

  return (
    <VStack gap={5}>
      <HStack hAlign="between" vAlign="center" gap={3} wrap="wrap">
        <HStack gap={2}>
          <Button
            label="刷新"
            variant="secondary"
            icon={<Icon icon={RefreshCw} size="sm" />}
            isLoading={isRefreshing}
            onClick={refresh}
          />
          <Button
            label="管理激活码"
            variant="primary"
            icon={<Icon icon={KeyRound} size="sm" />}
            onClick={() => navigate('/codes')}
          />
        </HStack>
      </HStack>

      <Grid columns={{ minWidth: 220, max: 4 }} gap={4}>
        {[
          { label: '历史设备', value: devices.length, icon: MonitorSmartphone },
          { label: '在线设备', value: onlineCount, icon: Wifi },
          { label: '离线设备', value: offlineCount, icon: WifiOff },
          { label: '占线设备', value: boundCount, icon: KeyRound },
        ].map((item) => (
          <Card key={item.label} padding={5} elevation="low" width="100%">
            <HStack hAlign="between" vAlign="center">
              <VStack gap={0.5}>
                <Text type="supporting" color="secondary">
                  {item.label}
                </Text>
                <Heading level={2}>{item.value}</Heading>
              </VStack>
              <Icon icon={item.icon} size="lg" color="secondary" />
            </HStack>
          </Card>
        ))}
      </Grid>

      {error ? (
        <ErrorBanner title="设备列表加载失败" message={error} onRetry={refresh} />
      ) : null}

      <HStack hAlign="between" vAlign="center" gap={3} wrap="wrap">
        <SegmentedControl
          label="按在线状态筛选"
          value={onlineFilter}
          onChange={(value) => setOnlineFilter(value as OnlineFilter)}
        >
          <SegmentedControlItem value="all" label={`全部 ${devices.length}`} />
          <SegmentedControlItem value="online" label={`在线 ${onlineCount}`} />
          <SegmentedControlItem value="offline" label={`离线 ${offlineCount}`} />
        </SegmentedControl>
        <TextInput
          label="搜索设备"
          isLabelHidden
          value={search}
          onChange={setSearch}
          placeholder="搜索设备名称、指纹或激活码"
          startIcon="search"
          width={320}
        />
      </HStack>

      <Table
        data={filtered as DeviceRow[]}
        columns={columns}
        idKey="id"
        density="balanced"
        hasHover
        emptyState={
          <EmptyState
            title={devices.length ? '没有匹配的设备' : '还没有设备接入'}
            description={
              devices.length
                ? '尝试切换在线状态或修改搜索关键词。'
                : '客户端首次使用激活码后会出现在这里，并展示对应占线状态。'
            }
            icon={<Icon icon={MonitorSmartphone} size="lg" />}
            actions={
              devices.length ? (
                <Button
                  label="清除筛选"
                  variant="secondary"
                  onClick={() => {
                    setSearch('')
                    setOnlineFilter('all')
                  }}
                />
              ) : (
                <Button
                  label="前往创建激活码"
                  variant="primary"
                  icon={<Icon icon={KeyRound} size="sm" />}
                  onClick={() => navigate('/codes')}
                />
              )
            }
          />
        }
      />

      <HStack hAlign="between" gap={3} wrap="wrap">
        <Text type="supporting" color="secondary">
          显示 {filtered.length} / {devices.length} 台设备
        </Text>
        <HStack gap={1.5} vAlign="center">
          <Icon icon={Wifi} size="sm" color="success" />
          <Text type="supporting" color="secondary">
            在线状态每 12 秒自动同步
          </Text>
        </HStack>
      </HStack>

      {unbindTarget?.bound_code ? (
        <UnbindDialog
          codeId={unbindTarget.bound_code.id}
          codeValue={unbindTarget.bound_code.code}
          machineName={unbindTarget.machine_name}
          onClose={() => setUnbindTarget(null)}
          onSuccess={() => void refresh()}
        />
      ) : null}

      {rebindTarget ? (
        <AllowDeviceRebindDialog
          device={rebindTarget}
          onClose={() => setRebindTarget(null)}
          onAllowed={() => void handleRebindAllowed(rebindTarget)}
        />
      ) : null}
    </VStack>
  )
}
