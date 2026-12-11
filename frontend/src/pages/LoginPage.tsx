import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { AppShell } from '@astryxdesign/core/AppShell'
import { Button } from '@astryxdesign/core/Button'
import { Card } from '@astryxdesign/core/Card'
import { Center } from '@astryxdesign/core/Center'
import { Icon } from '@astryxdesign/core/Icon'
import { HStack, VStack } from '@astryxdesign/core/Layout'
import { Heading, Text } from '@astryxdesign/core/Text'
import { TextInput } from '@astryxdesign/core/TextInput'

import { useAuth } from '../auth/AuthContext'
import { ThemeModeToggle } from '../components/ThemeModeToggle'

interface LoginLocationState {
  from?: string
}

type ErrorField = 'username' | 'password' | null

export function LoginPage() {
  const { admin, isLoading, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [errorField, setErrorField] = useState<ErrorField>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const from = (location.state as LoginLocationState | null)?.from ?? '/'

  if (isLoading) {
    return (
      <Center axis="both" padding={6} minHeight="100vh">
        <Text type="body" color="secondary">
          正在恢复管理会话…
        </Text>
      </Center>
    )
  }

  if (admin) return <Navigate to="/" replace />

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!username.trim()) {
      setError('请输入管理员账号')
      setErrorField('username')
      return
    }
    if (!password) {
      setError('请输入密码')
      setErrorField('password')
      return
    }

    setError(null)
    setErrorField(null)
    setIsSubmitting(true)
    try {
      await login(username.trim(), password)
      navigate(from === '/login' ? '/' : from, { replace: true })
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : '登录失败，请稍后重试')
      setErrorField('password')
    } finally {
      setIsSubmitting(false)
    }
  }

  const usernameStatus =
    errorField === 'username' && error
      ? { type: 'error' as const, message: error }
      : undefined
  const passwordStatus =
    errorField === 'password' && error
      ? { type: 'error' as const, message: error }
      : undefined

  return (
    <AppShell height="fill" contentPadding={0}>
      <Center axis="both" padding={6} height="100%">
        <VStack gap={5} hAlign="center" width="100%" maxWidth="min(100%, 26rem)">
          <HStack hAlign="end" width="100%">
            <ThemeModeToggle />
          </HStack>
          <VStack gap={2} hAlign="center">
            <Icon icon="wrench" size="lg" color="accent" />
            <VStack gap={1} hAlign="center">
              <Text type="body" weight="bold" size="xl">
                KeyGate
              </Text>
              <Text type="supporting" color="secondary">
                机器授权控制台
              </Text>
            </VStack>
          </VStack>

          <Card padding={8} width="100%" elevation="low">
            <VStack gap={5} hAlign="stretch">
              <Heading level={2} accessibilityLevel={1}>
                管理员登录
              </Heading>

              <form onSubmit={handleSubmit} noValidate>
                <VStack gap={4} hAlign="stretch">
                  <TextInput
                    label="管理员账号"
                    value={username}
                    onChange={(value) => {
                      setUsername(value)
                      setError(null)
                      setErrorField(null)
                    }}
                    size="lg"
                    hasAutoFocus
                    autoComplete="username"
                    status={usernameStatus}
                  />
                  <TextInput
                    label="密码"
                    type="password"
                    value={password}
                    onChange={(value) => {
                      setPassword(value)
                      setError(null)
                      setErrorField(null)
                    }}
                    size="lg"
                    autoComplete="current-password"
                    status={passwordStatus}
                  />
                  <Button
                    label={isSubmitting ? '正在验证…' : '进入控制台'}
                    type="submit"
                    variant="primary"
                    size="lg"
                    width="100%"
                    isLoading={isSubmitting}
                  />
                </VStack>
              </form>
            </VStack>
          </Card>
        </VStack>
      </Center>
    </AppShell>
  )
}
