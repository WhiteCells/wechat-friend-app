import { Suspense, useEffect } from 'react'
import {
  LayoutDashboard,
  KeyRound,
  LogOut,
  MonitorSmartphone,
  UserRound,
  type LucideIcon,
} from 'lucide-react'
import { AppShell } from '@astryxdesign/core/AppShell'
import { Divider } from '@astryxdesign/core/Divider'
import { Icon } from '@astryxdesign/core/Icon'
import { HStack, Layout, LayoutContent, VStack } from '@astryxdesign/core/Layout'
import { NavIcon } from '@astryxdesign/core/NavIcon'
import {
  SideNav,
  SideNavHeading,
  SideNavItem,
  SideNavSection,
} from '@astryxdesign/core/SideNav'
import { StatusDot } from '@astryxdesign/core/StatusDot'
import { Heading, Text } from '@astryxdesign/core/Text'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext'
import { preloadPollingData } from '../hooks/usePolling'
import { PageLoading } from './PageState'
import { PageTransition } from './PageTransition'
import { ThemeModeToggle } from './ThemeModeToggle'

interface NavItem {
  to: string
  label: string
  icon: LucideIcon
}

const navigation: NavItem[] = [
  { to: '/', label: '运行总览', icon: LayoutDashboard },
  { to: '/codes', label: '激活码', icon: KeyRound },
  { to: '/devices', label: '设备占线', icon: MonitorSmartphone },
]

const pageTitles: Record<string, { title: string; eyebrow: string; description: string }> = {
  '/': {
    title: '运行总览',
    eyebrow: 'CONTROL ROOM',
    description: '掌握授权码占线情况与设备实时状态。',
  },
  '/codes': {
    title: '激活码',
    eyebrow: 'LICENSE INVENTORY',
    description: '新增、检索并管理一机一码授权。',
  },
  '/devices': {
    title: '设备占线',
    eyebrow: 'DEVICE OCCUPANCY',
    description: '查看已绑定设备，及时处理授权释放。',
  },
}

const notFoundMeta = {
  title: '页面未找到',
  eyebrow: 'NOT FOUND',
  description: '请求的控制台页面不存在。',
}

const today = new Intl.DateTimeFormat('zh-CN', {
  month: 'long',
  day: 'numeric',
  weekday: 'short',
}).format(new Date())

function PageHeader() {
  const location = useLocation()
  const meta = pageTitles[location.pathname] ?? notFoundMeta

  return (
    <HStack hAlign="between" vAlign="start" gap={4} wrap="wrap">
      <VStack gap={1}>
        <Text type="supporting" color="secondary">
          {meta.eyebrow}
        </Text>
        <Heading level={1} accessibilityLevel={1}>
          {meta.title}
        </Heading>
        <Text type="supporting" color="secondary">
          {meta.description}
        </Text>
      </VStack>
      <HStack gap={3} vAlign="center">
        <ThemeModeToggle />
        <HStack gap={1.5} vAlign="center">
          <StatusDot variant="success" label="自动同步中" isPulsing />
          <Text type="supporting" color="secondary">
            自动同步
          </Text>
        </HStack>
        <Text type="supporting" color="secondary">
          {today}
        </Text>
      </HStack>
    </HStack>
  )
}

export function AppLayout() {
  const { admin, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()

  useEffect(() => {
    // Warm the other list caches after the first paint so tab switches can show
    // previous data immediately while a fresh request runs in the background.
    const timer = window.setTimeout(() => {
      void preloadPollingData(['/admin/activation-codes', '/admin/devices'])
    }, 700)
    return () => window.clearTimeout(timer)
  }, [])

  const goTo = (to: string) => (event: React.MouseEvent) => {
    event.preventDefault()
    navigate(to)
  }

  return (
    <AppShell
      height="fill"
      contentPadding={0}
      sideNav={
        <SideNav
          collapsible
          resizable={{ defaultWidth: 264, minWidth: 220, maxWidth: 340 }}
          header={
            <SideNavHeading
              heading="KeyGate"
              subheading="机器授权控制台"
              icon={<NavIcon icon={<Icon icon="wrench" size="sm" />} />}
            />
          }
          footer={
            <SideNavSection title="账户" isHeaderHidden>
              <SideNavItem
                label={admin?.username ?? '管理员'}
                icon={<Icon icon={UserRound} size="sm" />}
                endContent={<Text type="supporting" color="secondary">管理员</Text>}
              />
              <SideNavItem
                label="退出登录"
                icon={<Icon icon={LogOut} size="sm" />}
                onClick={logout}
              />
            </SideNavSection>
          }
        >
          <SideNavSection title="管理" isHeaderHidden>
            {navigation.map((item) => (
              <SideNavItem
                key={item.to}
                label={item.label}
                href={item.to}
                icon={<Icon icon={item.icon} size="sm" />}
                isSelected={location.pathname === item.to}
                onClick={goTo(item.to)}
              />
            ))}
          </SideNavSection>
          <Divider />
          <SideNavSection title="授权状态" isHeaderHidden>
            <SideNavItem
              label="一机一码"
              icon={<Icon icon="success" size="sm" />}
              endContent={<Text type="supporting" color="secondary">运行中</Text>}
            />
            <SideNavItem
              label="登录前复核"
              icon={<Icon icon="success" size="sm" />}
              endContent={<Text type="supporting" color="secondary">已启用</Text>}
            />
          </SideNavSection>
        </SideNav>
      }
    >
      <Layout
        height="fill"
        contentWidth={1440}
        content={
          <LayoutContent padding={6}>
            <PageTransition>
              <PageHeader />
              <Suspense fallback={<PageLoading label="正在切换页面" />}>
                <Outlet />
              </Suspense>
            </PageTransition>
          </LayoutContent>
        }
      />
    </AppShell>
  )
}
