import { useState } from 'react'
import { Banner } from '@astryxdesign/core/Banner'
import { Button } from '@astryxdesign/core/Button'
import { Card } from '@astryxdesign/core/Card'
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog'
import { Divider } from '@astryxdesign/core/Divider'
import { HStack, VStack } from '@astryxdesign/core/Layout'
import { Text } from '@astryxdesign/core/Text'

import { api } from '../api/client'
import type { Device } from '../api/types'
import { formatRelative } from '../utils/format'

interface AllowDeviceRebindDialogProps {
  device: Device
  onClose: () => void
  onAllowed: () => void
}

export function AllowDeviceRebindDialog({
  device,
  onClose,
  onAllowed,
}: AllowDeviceRebindDialogProps) {
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const close = () => {
    if (!isSubmitting) onClose()
  }

  const handleAllow = async () => {
    setError(null)
    setIsSubmitting(true)
    try {
      await api.allowDeviceRebind(device.id)
      onAllowed()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : '解除限制失败，请稍后重试')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <Dialog
      isOpen
      onOpenChange={(open) => {
        if (!open) close()
      }}
      width={520}
      maxHeight="min(88dvh, 720px)"
      purpose="form"
      padding={5}
    >
      <DialogHeader
        title="解除设备限制"
        subtitle="允许此设备重新绑定曾解绑的激活码。"
        onOpenChange={() => close()}
      />

      <VStack gap={4}>
        <Banner
          status="warning"
          title="仅在确认设备可信时操作"
          description="解除后，该设备可以重新使用下列激活码完成绑定。"
        />

        <Card variant="muted" padding={4} width="100%">
          <VStack gap={0}>
            {device.revoked_codes.map((revoked, index) => (
              <VStack key={revoked.id} gap={0} width="100%">
                {index > 0 ? <Divider /> : null}
                <VStack gap={1} paddingBlock={2}>
                  <HStack hAlign="between" gap={2} wrap="wrap">
                    <Text type="code">{revoked.code}</Text>
                    <Text type="supporting" color="secondary">
                      {formatRelative(revoked.revoked_at)}
                    </Text>
                  </HStack>
                  {revoked.reason ? (
                    <Text type="supporting" color="secondary">
                      解绑原因：{revoked.reason}
                    </Text>
                  ) : null}
                </VStack>
              </VStack>
            ))}
          </VStack>
        </Card>

        {error ? <Banner status="error" title="无法解除限制" description={error} /> : null}

        <HStack hAlign="end" gap={2} wrap="wrap">
          <Button label="取消" variant="ghost" onClick={close} isDisabled={isSubmitting} />
          <Button
            label="允许重绑"
            variant="primary"
            onClick={() => void handleAllow()}
            isLoading={isSubmitting}
          />
        </HStack>
      </VStack>
    </Dialog>
  )
}
