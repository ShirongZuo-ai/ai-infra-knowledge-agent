<template>
  <el-config-provider>
    <main class="workbench">
      <header class="workbench-header">
        <div class="brand-block">
          <div class="brand-mark">AI</div>
          <div>
            <h1>AI 基建产业链知识图谱</h1>
            <p>产业链分层、主体关系、证据追溯与 Agent 问答工作台</p>
          </div>
        </div>

        <div class="header-controls">
          <el-select model-value="AI基建" size="large" class="industry-select" disabled>
            <el-option label="AI基建" value="AI基建" />
          </el-select>
          <el-button :icon="Refresh" :loading="loading" @click="initialize">刷新数据</el-button>
          <el-tag :type="health?.status === 'ok' ? 'success' : 'warning'" effect="light">
            {{ health?.status === 'ok' ? '后端在线' : '等待后端' }}
          </el-tag>
        </div>
      </header>

      <section class="metrics-row">
        <MetricCard label="节点" :value="metrics.nodes" hint="产业主体" :icon="Grid" />
        <MetricCard label="关系" :value="metrics.edges" hint="上下游连接" :icon="Connection" />
        <MetricCard label="证据" :value="metrics.evidence" hint="来源追溯" :icon="DocumentChecked" />
        <MetricCard label="层级" :value="metrics.layers" hint="产业分层" :icon="DataLine" />
      </section>

      <section class="workspace-grid">
        <LayerSidebar
          :taxonomy="taxonomy"
          :selected-node-id="selectedNodeId"
          @select-node="selectNode"
        />

        <section class="workspace-main">
          <SearchCommand
            :query="searchQuery"
            :result="searchResult"
            :loading="searching"
            @search="runSearch"
            @clear="clearSearch"
            @select-node="selectNode"
          />

          <el-card class="main-card" shadow="never">
            <el-tabs v-model="activeMainTab" class="main-tabs">
              <el-tab-pane label="产业拆解" name="tree">
                <div
                  class="workbench-tab-content"
                  :class="{ 'workbench-tab-content--scroll': activeMainTab === 'tree' }"
                >
                  <IndustryTree
                    :taxonomy="taxonomy"
                    :active="activeMainTab === 'tree'"
                    @select-node="selectNode"
                  />
                </div>
              </el-tab-pane>
              <el-tab-pane label="产业地图" name="map">
                <div
                  class="workbench-tab-content"
                  :class="{ 'workbench-tab-content--canvas': activeMainTab === 'map' }"
                >
                  <IndustryMap
                    v-loading="loading"
                    :layers="mapLayers"
                    :selected-node-id="selectedNodeId"
                    @select-node="selectNode"
                  />
                </div>
              </el-tab-pane>
              <el-tab-pane label="关系网络" name="network">
                <div
                  class="workbench-tab-content"
                  :class="{ 'workbench-tab-content--canvas': activeMainTab === 'network' }"
                >
                  <RelationNetwork
                    :graph="graph"
                    :selected-node-id="selectedNodeId"
                    :active="activeMainTab === 'network'"
                    @select-node="selectNode"
                  />
                </div>
              </el-tab-pane>
              <el-tab-pane label="战略决策" name="decision">
                <div
                  class="workbench-tab-content"
                  :class="{ 'workbench-tab-content--scroll': activeMainTab === 'decision' }"
                >
                  <DecisionAnalysisPanel />
                </div>
              </el-tab-pane>
            </el-tabs>
          </el-card>
        </section>

        <section class="workspace-right">
          <NodeDetailPanel
            :node="selectedNode"
            :detail="nodeDetail"
            :graph="graph"
            :loading="detailLoading"
            @ask="handleProfileAsk"
            @select-node="selectNode"
          />
        </section>
      </section>

      <AgentFloatingChat
        ref="chatRef"
        :history="agentHistory"
        :loading="asking"
        :selected-node="selectedNode"
        @ask="ask"
        @select-node="selectNode"
      />
    </main>
  </el-config-provider>
</template>

<script setup lang="ts">
import {
  Connection,
  DataLine,
  DocumentChecked,
  Grid,
  Refresh,
} from '@element-plus/icons-vue';
import { onMounted, ref } from 'vue';

import AgentFloatingChat from '@/components/AgentFloatingChat.vue';
import DecisionAnalysisPanel from '@/components/DecisionAnalysisPanel.vue';
import IndustryMap from '@/components/IndustryMap.vue';
import IndustryTree from '@/components/IndustryTree.vue';
import LayerSidebar from '@/components/LayerSidebar.vue';
import MetricCard from '@/components/MetricCard.vue';
import NodeDetailPanel from '@/components/NodeDetailPanel.vue';
import RelationNetwork from '@/components/RelationNetwork.vue';
import SearchCommand from '@/components/SearchCommand.vue';
import { useGraphWorkbench } from '@/composables/useGraphWorkbench';

// 默认打开树状拆解：演示时先看结构，再进地图看明细。
const activeMainTab = ref('tree');
const chatRef = ref<InstanceType<typeof AgentFloatingChat> | null>(null);

// 实体画像里点「推荐问题」→ 打开右下角问答,把问题填入输入框由用户确认发送。
function handleProfileAsk(question: string) {
  chatRef.value?.openWithDraft(question);
}

const {
  loading,
  searching,
  detailLoading,
  asking,
  health,
  graph,
  selectedNode,
  selectedNodeId,
  nodeDetail,
  searchQuery,
  searchResult,
  agentHistory,
  mapLayers,
  taxonomy,
  metrics,
  initialize,
  selectNode,
  runSearch,
  clearSearch,
  ask,
} = useGraphWorkbench();

onMounted(() => {
  initialize();
});
</script>
