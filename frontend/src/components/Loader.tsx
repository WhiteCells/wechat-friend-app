import { AppShell } from '@astryxdesign/core/AppShell'
import { Center } from '@astryxdesign/core/Center'
import { Spinner } from '@astryxdesign/core/Spinner'

export function PageLoader({ label = '正在加载数据' }: { label?: string }) {
  return (
    <AppShell height="fill" contentPadding={0}>
      <Center axis="both" height="100%" padding={6}>
        <Spinner size="lg" label={label} aria-label={label} />
      </Center>
    </AppShell>
  )
}
