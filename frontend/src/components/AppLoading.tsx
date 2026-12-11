import { AppShell } from '@astryxdesign/core/AppShell'
import { Center } from '@astryxdesign/core/Center'
import { Icon } from '@astryxdesign/core/Icon'
import { VStack } from '@astryxdesign/core/Layout'
import { Spinner } from '@astryxdesign/core/Spinner'
import { Text } from '@astryxdesign/core/Text'

export function AppLoading({ label = '正在验证登录状态' }: { label?: string }) {
  return (
    <AppShell height="fill" contentPadding={0}>
      <Center axis="both" height="100%" padding={6}>
        <VStack gap={3} hAlign="center">
          <Icon icon="wrench" size="lg" color="accent" />
          <Text type="body" weight="bold" size="lg">
            KeyGate
          </Text>
          <Spinner size="md" label={label} aria-label={label} />
        </VStack>
      </Center>
    </AppShell>
  )
}
