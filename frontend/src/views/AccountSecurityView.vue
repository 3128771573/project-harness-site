<template>
  <WorkspaceLayout>
    <header class="security-page-heading"><h1>账号安全</h1><p>设置登录验证，管理已登录的设备与会话。</p></header>
    <AccountPasskeysPanel />
    <AccountMfaPanel />
    <AccountSessionsPanel />
  </WorkspaceLayout>
</template>
<script setup>
import WorkspaceLayout from '../layouts/WorkspaceLayout.vue'
import AccountMfaPanel from '../components/AccountMfaPanel.vue'
import AccountPasskeysPanel from '../components/AccountPasskeysPanel.vue'
import AccountSessionsPanel from '../components/AccountSessionsPanel.vue'
</script>
<style scoped src="../assets/security-sessions.css"></style>
