import { Banner } from '@astryxdesign/core/Banner'
import { Button } from '@astryxdesign/core/Button'
import { Center } from '@astryxdesign/core/Center'
import { VStack } from '@astryxdesign/core/Layout'
import { Skeleton } from '@astryxdesign/core/Skeleton'
import { Spinner } from '@astryxdesign/core/Spinner'

export function PageLoading({ label = '正在加载数据' }: { label?: string }) {
  return (
    <Center axis="both" minHeight={280} padding={6}>
      <Spinner size="lg" label={label} aria-label={label} />
    </Center>
  )
}

export function TableSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <VStack gap={2} width="100%" padding={4}>
      {Array.from({ length: rows }).map((_, index) => (
        <Skeleton key={index} width="100%" height={42} radius="rounded" index={index} />
      ))}
    </VStack>
  )
}

export function ErrorBanner({
  title,
  message,
  onRetry,
}: {
  title: string
  message: string
  onRetry?: () => void
}) {
  return (
    <Banner
      status="error"
      title={title}
      description={message}
      endContent={
        onRetry ? (
          <Button label="重试" variant="secondary" size="sm" onClick={onRetry} />
        ) : undefined
      }
    />
  )
}
