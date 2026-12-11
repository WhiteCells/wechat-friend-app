import { HStack } from '@astryxdesign/core/Layout'
import { StatusDot } from '@astryxdesign/core/StatusDot'
import { Text } from '@astryxdesign/core/Text'

import type { CodeStatus } from '../api/types'

const codeStatusMeta = {
  available: { label: '待分配', variant: 'neutral' as const },
  bound: { label: '已占线', variant: 'warning' as const },
  disabled: { label: '已停用', variant: 'error' as const },
}

export function CodeStatusIndicator({ status }: { status: CodeStatus }) {
  const meta = codeStatusMeta[status]
  return (
    <HStack gap={1.5} vAlign="center">
      <StatusDot variant={meta.variant} label={meta.label} />
      <Text type="supporting" color="secondary">
        {meta.label}
      </Text>
    </HStack>
  )
}

export function OnlineStatusIndicator({ online }: { online: boolean }) {
  return (
    <HStack gap={1.5} vAlign="center">
      <StatusDot
        variant={online ? 'success' : 'neutral'}
        label={online ? '在线' : '离线'}
        isPulsing={online}
      />
      <Text type="supporting" color="secondary">
        {online ? '在线' : '离线'}
      </Text>
    </HStack>
  )
}
