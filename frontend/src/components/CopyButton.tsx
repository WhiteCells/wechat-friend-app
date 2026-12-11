import { useState } from 'react'
import { Button } from '@astryxdesign/core/Button'
import { Icon } from '@astryxdesign/core/Icon'
import { IconButton } from '@astryxdesign/core/IconButton'

import { copyText } from '../utils/format'

interface CopyButtonProps {
  value: string
  label?: string
  onCopied?: () => void
}

export function CopyButton({ value, label, onCopied }: CopyButtonProps) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    const success = await copyText(value)
    if (!success) return
    setCopied(true)
    onCopied?.()
    window.setTimeout(() => setCopied(false), 1600)
  }

  if (label) {
    return (
      <Button
        label={copied ? '已复制' : label}
        variant="secondary"
        size="sm"
        icon={<Icon icon={copied ? 'check' : 'copy'} size="sm" />}
        onClick={handleCopy}
      />
    )
  }

  return (
    <IconButton
      label={copied ? '已复制' : `复制 ${value}`}
      icon={<Icon icon={copied ? 'check' : 'copy'} size="sm" />}
      variant="ghost"
      size="sm"
      tooltip={copied ? '已复制' : '复制'}
      onClick={handleCopy}
    />
  )
}
