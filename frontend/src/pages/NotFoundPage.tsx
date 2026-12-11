import { Compass } from 'lucide-react'
import { Button } from '@astryxdesign/core/Button'
import { Center } from '@astryxdesign/core/Center'
import { EmptyState } from '@astryxdesign/core/EmptyState'
import { Icon } from '@astryxdesign/core/Icon'
import { useNavigate } from 'react-router-dom'

export function NotFoundPage() {
  const navigate = useNavigate()

  return (
    <Center axis="both" minHeight={420} padding={6}>
      <EmptyState
        title="这个页面不在授权范围内"
        description="你访问的控制台页面不存在，或入口地址已经调整。"
        icon={<Icon icon={Compass} size="lg" />}
        headingLevel={2}
        actions={
          <Button
            label="返回运行总览"
            variant="primary"
            onClick={() => navigate('/')}
          />
        }
      />
    </Center>
  )
}
