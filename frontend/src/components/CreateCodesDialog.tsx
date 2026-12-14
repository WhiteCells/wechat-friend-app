import { useState, type FormEvent } from 'react'
import { Banner } from '@astryxdesign/core/Banner'
import { Button } from '@astryxdesign/core/Button'
import type { ISODateString } from '@astryxdesign/core/Calendar'
import { Card } from '@astryxdesign/core/Card'
import { DateInput } from '@astryxdesign/core/DateInput'
import { Dialog, DialogHeader } from '@astryxdesign/core/Dialog'
import { Divider } from '@astryxdesign/core/Divider'
import { HStack, VStack } from '@astryxdesign/core/Layout'
import {
  SegmentedControl,
  SegmentedControlItem,
} from '@astryxdesign/core/SegmentedControl'
import { Text } from '@astryxdesign/core/Text'
import { TextArea } from '@astryxdesign/core/TextArea'
import { TextInput } from '@astryxdesign/core/TextInput'
import { useToast } from '@astryxdesign/core/Toast'

import { api } from '../api/client'
import type { ActivationCode, CodeExpiryMode } from '../api/types'
import { formatDate } from '../utils/format'
import { CopyButton } from './CopyButton'

interface CreateCodesDialogProps {
  onClose: () => void
  onCreated: () => void
}

type CreationMode = 'generated' | 'custom'

function todayIso(): ISODateString {
  const today = new Date()
  const month = String(today.getMonth() + 1).padStart(2, '0')
  const day = String(today.getDate()).padStart(2, '0')
  return `${today.getFullYear()}-${month}-${day}` as ISODateString
}

export function CreateCodesDialog({ onClose, onCreated }: CreateCodesDialogProps) {
  const showToast = useToast()
  const [mode, setMode] = useState<CreationMode>('generated')
  const [countInput, setCountInput] = useState('1')
  const [customCode, setCustomCode] = useState('')
  const [note, setNote] = useState('')
  const [expiryMode, setExpiryMode] = useState<CodeExpiryMode>('permanent')
  const [validDays, setValidDays] = useState('30')
  const [expiresOn, setExpiresOn] = useState<ISODateString | undefined>(undefined)
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [result, setResult] = useState<ActivationCode[] | null>(null)

  const close = () => {
    if (!isSubmitting) onClose()
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const count = Number.parseInt(countInput, 10)
    if (mode === 'generated' && (!Number.isFinite(count) || count < 1 || count > 100)) {
      setError('生成数量需在 1 到 100 之间')
      return
    }
    if (mode === 'custom' && customCode.trim().length < 4) {
      setError('自定义激活码至少需要 4 个字符')
      return
    }

    let days: number | null = null
    let expiresAt: string | null = null
    if (expiryMode === 'days') {
      days = Number.parseInt(validDays, 10)
      if (!Number.isFinite(days) || days < 1 || days > 3650) {
        setError('有效天数需在 1 到 3650 之间')
        return
      }
    } else if (expiryMode === 'date') {
      if (!expiresOn) {
        setError('请选择到期日期')
        return
      }
      const endOfDay = new Date(`${expiresOn}T23:59:59.999`)
      if (Number.isNaN(endOfDay.getTime()) || endOfDay.getTime() <= Date.now()) {
        setError('到期日期必须晚于当前时间')
        return
      }
      expiresAt = endOfDay.toISOString()
    }

    setError(null)
    setIsSubmitting(true)
    try {
      const response = await api.createCodes({
        count: mode === 'custom' ? 1 : count,
        note: note.trim() || null,
        custom_code: mode === 'custom' ? customCode.trim() : null,
        expiry_mode: expiryMode,
        valid_days: days,
        expires_at: expiresAt,
      })
      setResult(response.items)
      showToast({
        body: `已生成 ${response.count} 枚激活码`,
        uniqueID: `codes-created-${Date.now()}`,
      })
      onCreated()
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : '创建失败，请稍后重试')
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
      width={560}
      maxHeight="min(88dvh, 760px)"
      purpose="form"
      padding={5}
    >
      <DialogHeader
        title={result ? `已生成 ${result.length} 枚激活码` : '新增激活码'}
        subtitle={
          result
            ? '复制并保存激活码，客户端首次激活时完成绑定。'
            : '批量生成或创建自定义编码。'
        }
        onOpenChange={() => close()}
      />

      <VStack gap={4}>
        {result ? (
          <>
            <Banner
              status="success"
              title="激活码已进入待分配池"
              description="客户端首次激活时会自动完成一机一码绑定。"
            />
            <Card variant="muted" padding={4} width="100%">
              <VStack gap={0}>
                {result.map((item, index) => (
                  <VStack key={item.id} gap={0} width="100%">
                    {index > 0 ? <Divider /> : null}
                    <HStack
                      hAlign="between"
                      vAlign="center"
                      gap={3}
                      paddingBlock={2}
                      wrap="wrap"
                    >
                      <VStack gap={0.5}>
                        <Text type="code" wordBreak="break-all">
                          {item.code}
                        </Text>
                        <Text type="supporting" color="secondary">
                          {item.note || '无备注'}
                        </Text>
                        <Text type="supporting" color="secondary">
                          {item.expires_at ? `${formatDate(item.expires_at)} 到期` : '永久有效'}
                        </Text>
                      </VStack>
                      <CopyButton value={item.code} />
                    </HStack>
                  </VStack>
                ))}
              </VStack>
            </Card>
            <HStack hAlign="end" gap={2} wrap="wrap">
              <CopyButton
                value={result.map((item) => item.code).join('\n')}
                label="复制全部"
              />
              <Button label="完成" variant="primary" onClick={onClose} />
            </HStack>
          </>
        ) : (
          <form onSubmit={handleSubmit} noValidate>
            <VStack gap={4}>
              <SegmentedControl
                label="激活码生成方式"
                value={mode}
                onChange={(value) => {
                  setMode(value as CreationMode)
                  setError(null)
                }}
                layout="fill"
              >
                <SegmentedControlItem value="generated" label="自动生成" />
                <SegmentedControlItem value="custom" label="自定义编码" />
              </SegmentedControl>

              {mode === 'generated' ? (
                <TextInput
                  label="生成数量"
                  value={countInput}
                  onChange={(value) => setCountInput(value)}
                  inputMode="numeric"
                  description="最多 100 枚，格式 LIC-XXXX-XXXX-XXXX。"
                />
              ) : (
                <TextInput
                  label="自定义激活码"
                  value={customCode}
                  onChange={(value) => setCustomCode(value.toUpperCase())}
                  placeholder="例如：CLIENT-2026-001"
                  description="4–64 位，大写字母、数字或连字符。"
                />
              )}

              <SegmentedControl
                label="有效期"
                value={expiryMode}
                onChange={(value) => {
                  setExpiryMode(value as CodeExpiryMode)
                  setError(null)
                }}
                layout="fill"
              >
                <SegmentedControlItem value="permanent" label="永久有效" />
                <SegmentedControlItem value="days" label="按天数" />
                <SegmentedControlItem value="date" label="指定日期" />
              </SegmentedControl>

              {expiryMode === 'days' ? (
                <TextInput
                  label="有效天数"
                  value={validDays}
                  onChange={setValidDays}
                  inputMode="numeric"
                  description="从创建时刻起计算，1–3650 天，到期后客户端无法再授权。"
                />
              ) : null}

              {expiryMode === 'date' ? (
                <DateInput
                  label="到期日期"
                  value={expiresOn}
                  onChange={setExpiresOn}
                  min={todayIso()}
                  description="到期日当天 23:59 失效（本地时区）。"
                  isRequired
                />
              ) : null}

              <TextArea
                label="备注（选填）"
                value={note}
                onChange={setNote}
                maxLength={200}
                rows={3}
              />

              <Banner
                status="info"
                title="激活码创建后进入待分配状态"
                description="有效期只影响授权使用，不会自动占用设备。"
              />

              {error ? <Banner status="error" title="无法创建激活码" description={error} /> : null}

              <HStack hAlign="end" gap={2} wrap="wrap">
                <Button label="取消" variant="ghost" onClick={close} isDisabled={isSubmitting} />
                <Button
                  label="创建激活码"
                  type="submit"
                  variant="primary"
                  isLoading={isSubmitting}
                />
              </HStack>
            </VStack>
          </form>
        )}
      </VStack>
    </Dialog>
  )
}
