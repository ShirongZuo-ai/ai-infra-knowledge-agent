<template>
  <aside class="layer-sidebar">
    <div class="panel-title">
      <div>
        <span class="eyebrow">产业链节点</span>
        <h2>分层目录</h2>
      </div>
      <el-tag effect="plain" round>{{ totalNodes }} 主体</el-tag>
    </div>

    <el-scrollbar class="layer-sidebar__scroll">
      <el-collapse v-model="activeLayers">
        <el-collapse-item v-for="layer in taxonomy" :key="layer.key" :name="layer.key">
          <template #title>
            <div class="layer-sidebar__layer-title">
              <span>{{ layer.name }}</span>
              <el-badge :value="layer.nodeCount" type="primary" />
            </div>
          </template>

          <!-- L1 -->
          <div v-for="l1 in layer.children" :key="l1.key" class="tax-group tax-group--l1">
            <button type="button" class="tax-group__head" @click="toggle(l1.key)">
              <span>{{ l1.name }}</span>
              <small>{{ l1.nodeCount }}<el-icon class="tax-caret"><component :is="isOpen(l1.key) ? ArrowUp : ArrowDown" /></el-icon></small>
            </button>

            <div v-show="isOpen(l1.key)" class="tax-group__body">
              <!-- L2 -->
              <div v-for="l2 in l1.children" :key="l2.key" class="tax-group tax-group--l2">
                <button type="button" class="tax-group__head" @click="toggle(l2.key)">
                  <span>{{ l2.name }}</span>
                  <small>{{ l2.nodeCount }}<el-icon class="tax-caret"><component :is="isOpen(l2.key) ? ArrowUp : ArrowDown" /></el-icon></small>
                </button>

                <div v-show="isOpen(l2.key)" class="tax-group__body">
                  <!-- L3 -->
                  <div v-for="l3 in l2.children" :key="l3.key" class="tax-group tax-group--l3">
                    <button type="button" class="tax-group__head" @click="toggle(l3.key)">
                      <span>{{ l3.name }}</span>
                      <small>{{ l3.nodeCount }}<el-icon class="tax-caret"><component :is="isOpen(l3.key) ? ArrowUp : ArrowDown" /></el-icon></small>
                    </button>

                    <!-- 叶子:产品为主行,生产它的企业作为下挂胶囊 -->
                    <div v-show="isOpen(l3.key)" class="tax-group__leaves">
                      <div v-for="leaf in l3.leaves" :key="leaf.node.id" class="tax-leaf">
                        <button
                          :ref="(el) => setNodeRef(leaf.node.id, el)"
                          type="button"
                          class="node-list-item"
                          :class="{ 'is-active': leaf.node.id === selectedNodeId }"
                          @click="$emit('selectNode', leaf.node.id)"
                        >
                          <span>{{ leaf.node.name }}</span>
                          <small>{{ formatNodeType(leaf.node.type) }}</small>
                        </button>

                        <div v-if="leaf.companies.length" class="tax-leaf__companies">
                          <button
                            v-for="company in leaf.companies"
                            :key="company.id"
                            :ref="(el) => setNodeRef(company.id, el)"
                            type="button"
                            class="company-chip"
                            :class="{ 'is-active': company.id === selectedNodeId }"
                            @click="$emit('selectNode', company.id)"
                          >
                            {{ company.name }}
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>
    </el-scrollbar>
  </aside>
</template>

<script setup lang="ts">
import { ArrowDown, ArrowUp } from '@element-plus/icons-vue';
import { computed, nextTick, ref, watch } from 'vue';

import type { TaxonomyGroup } from '@/types/graph';
import { formatNodeType } from '@/utils/format';

const props = defineProps<{
  taxonomy: TaxonomyGroup[];
  selectedNodeId: string;
}>();

defineEmits<{
  selectNode: [nodeId: string];
}>();

const activeLayers = ref<string[]>([]);
// L1/L2/L3 分组默认收起,点开逐级下钻;记录哪些被展开。
const openKeys = ref<Set<string>>(new Set());
const nodeRefs = new Map<string, HTMLElement>();

const totalNodes = computed(() =>
  props.taxonomy.reduce((total, layer) => total + layer.nodeCount, 0),
);

function isOpen(key: string) {
  return openKeys.value.has(key);
}

function toggle(key: string) {
  const next = new Set(openKeys.value);
  if (next.has(key)) {
    next.delete(key);
  } else {
    next.add(key);
  }
  openKeys.value = next;
}

// 默认展开所有层(顶层),下面的 L1/L2/L3 收起。
watch(
  () => props.taxonomy,
  (groups) => {
    if (activeLayers.value.length === 0 && groups.length) {
      activeLayers.value = groups.map((layer) => layer.key);
    }
  },
  { immediate: true },
);

// 选中某实体时,自动展开它所在的 L1→L2→L3 路径并滚动定位。
watch(
  () => props.selectedNodeId,
  (nodeId) => {
    if (!nodeId) {
      return;
    }
    expandPathForNode(nodeId);
    scrollIntoView(nodeId);
  },
);

function setNodeRef(nodeId: string, el: Element | null) {
  if (el instanceof HTMLElement) {
    nodeRefs.set(nodeId, el);
  } else {
    nodeRefs.delete(nodeId);
  }
}

function expandPathForNode(nodeId: string) {
  for (const layer of props.taxonomy) {
    for (const l1 of layer.children) {
      for (const l2 of l1.children) {
        for (const l3 of l2.children) {
          const hit = l3.leaves.some(
            (leaf) => leaf.node.id === nodeId || leaf.companies.some((c) => c.id === nodeId),
          );
          if (hit) {
            if (!activeLayers.value.includes(layer.key)) {
              activeLayers.value = [...activeLayers.value, layer.key];
            }
            const next = new Set(openKeys.value);
            next.add(l1.key);
            next.add(l2.key);
            next.add(l3.key);
            openKeys.value = next;
            return;
          }
        }
      }
    }
  }
}

async function scrollIntoView(nodeId: string) {
  await nextTick();
  nodeRefs.get(nodeId)?.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' });
}
</script>
