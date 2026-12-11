import { useState, type FormEvent } from 'react'
import { Banner } from '@astryxdesign/core/Banner'
import { Button } from '@astryxdesign/core/Button'
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog'
import { Divider } from '@astryxdesign/core/Divider'
import { HStack, VStack } from '@astryxdesign/core/Layout'
import { Text } from '@astryxdesign/core/Text'
import { TextArea } from '@astryxdesign/core/TextArea'
import { useToast } from '@astryxdesign/core/Toast'

import { api } from '../api/client'

interface UnbindDialogProps {
  codeId: number
  codeValue: string
  machineName?: string | null
  onClose: () => void
  onSuccess: () => void
}

export function UnbindDialog({
  codeId,
  codeValue,
  machineName,
  onClose,
  onSuccess,
}: UnbindDialogProps) {
  const showToast = useToast()
  const [reason, setReason] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const close = () => {
    if (!isSubmitting) onClose()
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError(null)
    setIsSubmitting(true)
    try {
      await api.unbindCode(codeId, reason.trim())
      showToast({
        body: `${codeValue} 已恢复为可分配状态，原设备被禁止自动重绑。`,
        uniqueID: `unbound-${codeId}-${Date.now()}`,
      })
      onSuccess()
      onClose()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : '解绑失败，请稍后重试')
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
      width={480}
      maxHeight="min(88dvh, 720px)"
      purpose="form"
      padding={5}
    >
      <DialogHeader
        title="确认手动解绑"
        subtitle="解绑后激活码可分配，原设备不能自动重绑。"
        onOpenChange={() => close()}
      />

      <form onSubmit={handleSubmit}>
        <VStack gap={4}>
          <Banner
            status="warning"
            title="原设备将无法自动重新绑定此激活码"
            description="旧凭证会失效，重新授权需签发新激活码。"
          />

          <VStack gap={3} width="100%">
            <HStack hAlign="between" gap={3} wrap="wrap">
              <Text type="label" color="secondary">
                激活码
              </Text>
              <Text type="code" wordBreak="break-all">
                {codeValue}
              </Text>
            </HStack>
            <Divider />
            <HStack hAlign="between" gap={3} wrap="wrap">
              <Text type="label" color="secondary">
                绑定设备
              </Text>
              <Text type="body" wordBreak="break-word">
                {machineName || '未知设备'}
              </Text>
            </HStack>
          </VStack>

          <TextArea
            label="解绑原因（选填）"
            value={reason}
            onChange={setReason}
            placeholder="例如：客户更换电脑、设备返修"
            maxLength={200}
            rows={3}
          />

          {error ? <Banner status="error" title="解绑失败" description={error} /> : null}

          <HStack hAlign="end" gap={2} wrap="wrap">
            <Button label="取消" variant="ghost" onClick={close} isDisabled={isSubmitting} />
            <Button
              label="确认解绑"
              type="submit"
              variant="destructive"
              isLoading={isSubmitting}
            />
          </HStack>
        </VStack>
      </form>
    </Dialog>
  )
}
