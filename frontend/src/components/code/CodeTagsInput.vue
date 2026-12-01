<template><div class="ca-tags-input"><div class="ca-tag-values"><span v-for="value in modelValue" :key="value">{{value}}<button type="button" :aria-label="`移除${value}`" @click="emit('update:modelValue',modelValue.filter(x=>x!==value))">×</button></span><input v-model="text" :aria-label="label" :placeholder="modelValue.length?'继续添加…':placeholder" maxlength="40" @keydown="key" @blur="add()"></div><div class="ca-tag-suggestions"><button v-for="value in suggested" :key="value" type="button" @mousedown.prevent @click="add(value)">＋ {{value}}</button></div><small v-if="error" role="alert">{{error}}</small></div></template>
<script setup>
import {computed,ref} from 'vue'
const props=defineProps({modelValue:{type:Array,default:()=>[]},suggestions:{type:Array,default:()=>[]},label:String,placeholder:{type:String,default:'输入后按回车添加'}}),emit=defineEmits(['update:modelValue']),text=ref(''),error=ref('')
const suggested=computed(()=>props.suggestions.filter(x=>!props.modelValue.includes(x)&&x.toLowerCase().includes(text.value.toLowerCase())).slice(0,9))
function key(e){if(['Enter',',','，'].includes(e.key)&&!e.isComposing){e.preventDefault();add()}}
function add(value=text.value){value=value.trim();if(!value)return;if(props.modelValue.includes(value)){text.value='';return}if(props.modelValue.length>=12){error.value='最多添加12项';return}emit('update:modelValue',[...props.modelValue,value]);text.value='';error.value=''}
</script>
