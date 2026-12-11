import {
  Activity,
  Cpu,
  KeyRound,
  Link2,
  MonitorSmartphone,
  RefreshCw,
  Unlink,
  Wifi,
  type LucideIcon,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { Button } from '@astryxdesign/core/Button'
import { Card } from '@astryxdesign/core/Card'
import { Divider } from '@astryxdesign/core/Divider'
import { EmptyState } from '@astryxdesign/core/EmptyState'
import { Grid } from '@astryxdesign/core/Grid'
import { Icon } from '@astryxdesign/core/Icon'
import { HStack, VStack } from '@astryxdesign/core/Layout'
import { List, ListItem } from '@astryxdesign/core/List'
import { ProgressBar } from '@astryxdesign/core/ProgressBar'
import { Heading, Text } from '@astryxdesign/core/Text'
import { useNavigate } from 'react-router-dom'

import type { ActivationEvent, DashboardResponse } from '../api/types'
import { usePolling } from '../hooks/usePolling'
import { formatRelative, percent } from '../utils/format'
import { ErrorBanner, PageLoading } from '../components/PageState'

interface MetricCardProps {
  icon: LucideIcon
  label: string
  value: number
  suffix: string
  detail: ReactNode
}

const eventMeta: Record<
  ActivationEvent['action'],
  { label: string; icon: LucideIcon; color: 'success' | 'error' | 'warning' }
> = {
  bound: { label: '设备绑定', icon: Link2, color: 'success' },
  unbound: { label: '手动解绑', icon: Unlink, color: 'error' },
  disabled: { label: '停用激活码', icon: KeyRound, color: 'warning' },
  enabled: { label: '启用激活码', icon: KeyRound, color: 'success' },
  rebind_allowed: { label: '允许原设备重绑', icon: Link2, color: 'success' },
}

function MetricCard({ icon, label, value, suffix, detail }: MetricCardProps) {
  return (
    <Card padding={5} elevation="low" width="100%">
      <VStack gap={3}>
        <HStack hAlign="between" vAlign="center">
          <Text type="label" color="secondary">
            {label}
          </Text>
          <Icon icon={icon} size="md" color="secondary" />
        </HStack>
        <HStack gap={1} vAlign="end">
          <Heading level={2}>{value}</Heading>
          <Text type="supporting" color="secondary">
            {suffix}
          </Text>
        </HStack>
        <Text type="supporting" color="secondary">
          {detail}
        </Text>
      </VStack>
    </Card>
  )
}

export function DashboardPage() {
  const navigate = useNavigate()
  const { data, isLoading, isRefreshing, error, refresh } =
    usePolling<DashboardResponse>('/admin/dashboard', 10_000)

  const stats = data?.stats
  const onlineRate =
    stats && stats.total_devices > 0 ? (stats.online_devices / stats.total_devices) * 100 : 0

  if (isLoading && !data) return <PageLoading label="正在加载控制台数据" />

  return (
    <VStack gap={5}>
      <HStack hAlign="between" vAlign="center" gap={3} wrap="wrap">
        <HStack gap={1.5} vAlign="center">
          <Icon icon={Activity} size="sm" color="success" />
          <Text type="supporting" color="secondary">
            每 10 秒自动刷新
          </Text>
          {data?.generated_at ? (
            <Text type="supporting" color="secondary">
              更新于 {formatRelative(data.generated_at)}
            </Text>
          ) : null}
        </HStack>
        <Button
          label="刷新"
          variant="secondary"
          size="sm"
          icon={<Icon icon={RefreshCw} size="sm" />}
          isLoading={isRefreshing}
          onClick={refresh}
        />
      </HStack>

      {error ? (
        <ErrorBanner
          title="暂时无法获取控制台数据"
          message={error}
          onRetry={refresh}
        />
      ) : null}

      <Grid columns={{ minWidth: 220, max: 4 }} gap={4}>
        <MetricCard
          icon={KeyRound}
          label="激活码总量"
          value={stats?.total_codes ?? 0}
          suffix="枚"
          detail={`${stats?.available_codes ?? 0} 枚待分配 · ${stats?.disabled_codes ?? 0} 枚已停用`}
        />
        <MetricCard
          icon={Link2}
          label="已占线授权"
          value={stats?.bound_codes ?? 0}
          suffix="枚"
          detail={`当前占线率 ${percent(stats?.occupancy_rate ?? 0)}`}
        />
        <MetricCard
          icon={Wifi}
          label="在线设备"
          value={stats?.online_devices ?? 0}
          suffix="台"
          detail={`占全部设备的 ${percent(onlineRate)}`}
        />
        <MetricCard
          icon={Cpu}
          label="历史设备"
          value={stats?.total_devices ?? 0}
          suffix="台"
          detail={`${stats?.offline_devices ?? 0} 台当前离线`}
        />
      </Grid>

      <Grid columns={{ minWidth: 340, max: 2 }} gap={4}>
        <Card padding={6} elevation="low">
          <VStack gap={4}>
            <VStack gap={1}>
              <Text type="supporting" color="secondary">
                LICENSE OCCUPANCY
              </Text>
              <Heading level={2}>授权占线分布</Heading>
            </VStack>

            <HStack gap={2} vAlign="end">
              <Text type="body" size="4xl" weight="bold">
                {percent(stats?.occupancy_rate ?? 0)}
              </Text>
              <Text type="body" color="secondary">
                已占线
              </Text>
            </HStack>
            <ProgressBar
              label="授权占线率"
              value={stats?.occupancy_rate ?? 0}
              hasValueLabel
              variant="warning"
            />

            <HStack hAlign="between" gap={3}>
              <VStack gap={0.5}>
                <Text type="supporting" color="secondary">
                  已占线
                </Text>
                <Text type="body" weight="semibold">
                  {stats?.bound_codes ?? 0} 枚
                </Text>
              </VStack>
              <VStack gap={0.5}>
                <Text type="supporting" color="secondary">
                  可分配
                </Text>
                <Text type="body" weight="semibold">
                  {stats?.available_codes ?? 0} 枚
                </Text>
              </VStack>
              <VStack gap={0.5}>
                <Text type="supporting" color="secondary">
                  激活码池
                </Text>
                <Text type="body" weight="semibold">
                  {stats?.total_codes ?? 0} 枚
                </Text>
              </VStack>
            </HStack>

            <Divider />

            <HStack hAlign="between">
              <HStack gap={1.5} vAlign="center">
                <Icon icon={Wifi} size="sm" color="success" />
                <Text type="body">设备在线率</Text>
              </HStack>
              <Text type="body" weight="semibold">
                {percent(onlineRate)}
              </Text>
            </HStack>
            <ProgressBar
              label="设备在线率"
              value={onlineRate}
              isLabelHidden
              variant="success"
            />

            <HStack gap={2} wrap="wrap">
              <Button
                label="发放激活码"
                variant="primary"
                icon={<Icon icon={KeyRound} size="sm" />}
                onClick={() => navigate('/codes')}
              />
              <Button
                label="查看设备"
                variant="secondary"
                icon={<Icon icon={MonitorSmartphone} size="sm" />}
                onClick={() => navigate('/devices')}
              />
            </HStack>
          </VStack>
        </Card>

        <Card padding={6} elevation="low">
          <VStack gap={4}>
            <VStack gap={1}>
              <Text type="supporting" color="secondary">
                AUTHORIZATION FEED
              </Text>
              <Heading level={2}>最近授权动态</Heading>
            </VStack>

            {data?.recent_events.length ? (
              <List hasDividers density="compact">
                {data.recent_events.map((event) => {
                  const meta = eventMeta[event.action]
                  return (
                    <ListItem
                      key={event.id}
                      label={meta.label}
                      startContent={
                        <Icon icon={meta.icon} size="md" color={meta.color} />
                      }
                      description={
                        <VStack gap={0.5}>
                          <HStack gap={2} wrap="wrap">
                            <Text type="body">{event.machine_name ?? '未知设备'}</Text>
                            <Text type="code" color="secondary">
                              {event.code_value}
                            </Text>
                          </HStack>
                          <Text type="supporting" color="secondary">
                            {event.detail ?? `操作人：${event.actor}`}
                          </Text>
                        </VStack>
                      }
                      endContent={
                        <Text type="supporting" color="secondary">
                          {formatRelative(event.created_at)}
                        </Text>
                      }
                    />
                  )
                })}
              </List>
            ) : (
              <EmptyState
                title="暂无授权动态"
                description="新增激活码并完成首次客户端激活后，操作记录会显示在这里。"
                icon={<Icon icon="success" size="lg" />}
                isCompact
              />
            )}
          </VStack>
        </Card>
      </Grid>
    </VStack>
  )
}
