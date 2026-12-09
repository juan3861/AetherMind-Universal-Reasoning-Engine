/*
 * AetherMind SOTA v9 — Native Vulkan 1.2 Headless SPIR-V Compute Dispatcher
 * Targets AMD Radeon (RX 580 / Polaris / RDNA) without CUDA.
 * Compiles with clang++ (LLVM-MinGW) against Vulkan SDK vulkan-1.lib.
 */
#include <vulkan/vulkan.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

struct PushParams {
    uint32_t count;
};

static int32_t find_memory_type(
    const VkPhysicalDeviceMemoryProperties& mem_props,
    uint32_t type_filter,
    VkMemoryPropertyFlags properties
) {
    for (uint32_t i = 0; i < mem_props.memoryTypeCount; ++i) {
        if ((type_filter & (1u << i)) &&
            (mem_props.memoryTypes[i].propertyFlags & properties) == properties) {
            return static_cast<int32_t>(i);
        }
    }
    return -1;
}

static bool create_ssbo(
    VkDevice device,
    const VkPhysicalDeviceMemoryProperties& mem_props,
    VkDeviceSize size,
    VkBuffer& out_buf,
    VkDeviceMemory& out_mem
) {
    VkBufferCreateInfo binfo{};
    binfo.sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO;
    binfo.size = size;
    binfo.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT;
    binfo.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
    if (vkCreateBuffer(device, &binfo, nullptr, &out_buf) != VK_SUCCESS) {
        return false;
    }
    VkMemoryRequirements req{};
    vkGetBufferMemoryRequirements(device, out_buf, &req);
    int32_t mtype = find_memory_type(
        mem_props,
        req.memoryTypeBits,
        VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT
    );
    if (mtype < 0) {
        vkDestroyBuffer(device, out_buf, nullptr);
        out_buf = VK_NULL_HANDLE;
        return false;
    }
    VkMemoryAllocateInfo ainfo{};
    ainfo.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO;
    ainfo.allocationSize = req.size;
    ainfo.memoryTypeIndex = static_cast<uint32_t>(mtype);
    if (vkAllocateMemory(device, &ainfo, nullptr, &out_mem) != VK_SUCCESS) {
        vkDestroyBuffer(device, out_buf, nullptr);
        out_buf = VK_NULL_HANDLE;
        return false;
    }
    if (vkBindBufferMemory(device, out_buf, out_mem, 0) != VK_SUCCESS) {
        vkFreeMemory(device, out_mem, nullptr);
        vkDestroyBuffer(device, out_buf, nullptr);
        out_mem = VK_NULL_HANDLE;
        out_buf = VK_NULL_HANDLE;
        return false;
    }
    return true;
}

class VulkanComputeSession {
public:
    VkInstance instance = VK_NULL_HANDLE;
    VkPhysicalDevice phys = VK_NULL_HANDLE;
    VkDevice device = VK_NULL_HANDLE;
    VkQueue queue = VK_NULL_HANDLE;
    uint32_t compute_family = UINT32_MAX;
    VkPhysicalDeviceMemoryProperties mem_props{};
    VkDescriptorSetLayout desc_layout = VK_NULL_HANDLE;
    VkPipelineLayout pipe_layout = VK_NULL_HANDLE;
    VkShaderModule shader_mod = VK_NULL_HANDLE;
    VkPipeline pipeline = VK_NULL_HANDLE;
    VkDescriptorPool desc_pool = VK_NULL_HANDLE;
    VkCommandPool cmd_pool = VK_NULL_HANDLE;
    char device_name[VK_MAX_PHYSICAL_DEVICE_NAME_SIZE]{};
    bool ready = false;
    bool device_lost = false;
    VkResult last_vk_res = VK_SUCCESS;

    int init(const uint8_t* spv_bytes, uint32_t spv_len) {
        if (ready) return 0;
        if (!spv_bytes || spv_len < 16 || (spv_len % 4) != 0) return -10;

        VkApplicationInfo app{};
        app.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO;
        app.pApplicationName = "AetherMindVulkanCompute";
        app.applicationVersion = VK_MAKE_VERSION(9, 0, 0);
        app.apiVersion = VK_API_VERSION_1_2;

        VkInstanceCreateInfo ici{};
        ici.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;
        ici.pApplicationInfo = &app;
        if (vkCreateInstance(&ici, nullptr, &instance) != VK_SUCCESS) {
            return -1;
        }

        uint32_t dev_count = 0;
        vkEnumeratePhysicalDevices(instance, &dev_count, nullptr);
        if (dev_count == 0) return -2;
        std::vector<VkPhysicalDevice> devs(dev_count);
        vkEnumeratePhysicalDevices(instance, &dev_count, devs.data());

        int best_score = -1;
        for (VkPhysicalDevice pd : devs) {
            VkPhysicalDeviceProperties props{};
            vkGetPhysicalDeviceProperties(pd, &props);
            uint32_t qf_count = 0;
            vkGetPhysicalDeviceQueueFamilyProperties(pd, &qf_count, nullptr);
            std::vector<VkQueueFamilyProperties> qfs(qf_count);
            vkGetPhysicalDeviceQueueFamilyProperties(pd, &qf_count, qfs.data());
            for (uint32_t qi = 0; qi < qf_count; ++qi) {
                if (qfs[qi].queueFlags & VK_QUEUE_COMPUTE_BIT) {
                    int sc = (props.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU) ? 100 : 10;
                    if (std::strstr(props.deviceName, "Radeon") || std::strstr(props.deviceName, "AMD")) sc += 50;
                    if (sc > best_score) {
                        best_score = sc;
                        phys = pd;
                        compute_family = qi;
                        std::strncpy(device_name, props.deviceName, sizeof(device_name) - 1);
                    }
                    break;
                }
            }
        }
        if (phys == VK_NULL_HANDLE || compute_family == UINT32_MAX) return -3;
        vkGetPhysicalDeviceMemoryProperties(phys, &mem_props);

        float q_prio = 1.0f;
        VkDeviceQueueCreateInfo qci{};
        qci.sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO;
        qci.queueFamilyIndex = compute_family;
        qci.queueCount = 1;
        qci.pQueuePriorities = &q_prio;

        VkDeviceCreateInfo dci{};
        dci.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO;
        dci.queueCreateInfoCount = 1;
        dci.pQueueCreateInfos = &qci;
        if (vkCreateDevice(phys, &dci, nullptr, &device) != VK_SUCCESS) {
            return -4;
        }
        vkGetDeviceQueue(device, compute_family, 0, &queue);

        VkDescriptorSetLayoutBinding bindings[2]{};
        bindings[0].binding = 0;
        bindings[0].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
        bindings[0].descriptorCount = 1;
        bindings[0].stageFlags = VK_SHADER_STAGE_COMPUTE_BIT;
        bindings[1].binding = 1;
        bindings[1].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
        bindings[1].descriptorCount = 1;
        bindings[1].stageFlags = VK_SHADER_STAGE_COMPUTE_BIT;

        VkDescriptorSetLayoutCreateInfo dlci{};
        dlci.sType = VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO;
        dlci.bindingCount = 2;
        dlci.pBindings = bindings;
        if (vkCreateDescriptorSetLayout(device, &dlci, nullptr, &desc_layout) != VK_SUCCESS) return -5;

        VkPushConstantRange pcr{};
        pcr.stageFlags = VK_SHADER_STAGE_COMPUTE_BIT;
        pcr.offset = 0;
        pcr.size = sizeof(PushParams);

        VkPipelineLayoutCreateInfo plci{};
        plci.sType = VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO;
        plci.setLayoutCount = 1;
        plci.pSetLayouts = &desc_layout;
        plci.pushConstantRangeCount = 1;
        plci.pPushConstantRanges = &pcr;
        if (vkCreatePipelineLayout(device, &plci, nullptr, &pipe_layout) != VK_SUCCESS) return -6;

        VkShaderModuleCreateInfo smci{};
        smci.sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO;
        smci.codeSize = spv_len;
        smci.pCode = reinterpret_cast<const uint32_t*>(spv_bytes);
        if (vkCreateShaderModule(device, &smci, nullptr, &shader_mod) != VK_SUCCESS) return -7;

        VkComputePipelineCreateInfo cpci{};
        cpci.sType = VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO;
        cpci.layout = pipe_layout;
        cpci.stage.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
        cpci.stage.stage = VK_SHADER_STAGE_COMPUTE_BIT;
        cpci.stage.module = shader_mod;
        cpci.stage.pName = "main";
        if (vkCreateComputePipelines(device, VK_NULL_HANDLE, 1, &cpci, nullptr, &pipeline) != VK_SUCCESS) return -8;

        VkDescriptorPoolSize dps{};
        dps.type = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
        dps.descriptorCount = 16;
        VkDescriptorPoolCreateInfo dpci{};
        dpci.sType = VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO;
        dpci.flags = VK_DESCRIPTOR_POOL_CREATE_FREE_DESCRIPTOR_SET_BIT;
        dpci.maxSets = 8;
        dpci.poolSizeCount = 1;
        dpci.pPoolSizes = &dps;
        if (vkCreateDescriptorPool(device, &dpci, nullptr, &desc_pool) != VK_SUCCESS) return -9;

        VkCommandPoolCreateInfo cmdpci{};
        cmdpci.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO;
        cmdpci.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
        cmdpci.queueFamilyIndex = compute_family;
        if (vkCreateCommandPool(device, &cmdpci, nullptr, &cmd_pool) != VK_SUCCESS) return -11;

        ready = true;
        return 0;
    }

    int dispatch_varentropy(const float* logits, uint32_t count, float* out_h, float* out_v) {
        if (!ready || !logits || count == 0 || !out_h || !out_v) return -20;

        VkBuffer in_buf = VK_NULL_HANDLE, out_buf = VK_NULL_HANDLE;
        VkDeviceMemory in_mem = VK_NULL_HANDLE, out_mem = VK_NULL_HANDLE;
        VkDescriptorSet dset = VK_NULL_HANDLE;
        VkCommandBuffer cmd = VK_NULL_HANDLE;
        VkFence fence = VK_NULL_HANDLE;

        VkDeviceSize in_bytes = static_cast<VkDeviceSize>(count) * sizeof(float);
        VkDeviceSize out_bytes = 2 * sizeof(float);
        if (!create_ssbo(device, mem_props, in_bytes, in_buf, in_mem)) return -21;
        if (!create_ssbo(device, mem_props, out_bytes, out_buf, out_mem)) {
            vkFreeMemory(device, in_mem, nullptr);
            vkDestroyBuffer(device, in_buf, nullptr);
            return -22;
        }

        void* mapped_in = nullptr;
        if (vkMapMemory(device, in_mem, 0, in_bytes, 0, &mapped_in) != VK_SUCCESS) {
            return -23;
        }
        std::memcpy(mapped_in, logits, static_cast<size_t>(in_bytes));
        vkUnmapMemory(device, in_mem);

        VkDescriptorSetAllocateInfo dsai{};
        dsai.sType = VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO;
        dsai.descriptorPool = desc_pool;
        dsai.descriptorSetCount = 1;
        dsai.pSetLayouts = &desc_layout;
        int rc = 0;
        if (vkAllocateDescriptorSets(device, &dsai, &dset) != VK_SUCCESS) {
            rc = -24;
            goto cleanup;
        }

        {
            VkDescriptorBufferInfo dbis[2]{};
            dbis[0].buffer = in_buf;
            dbis[0].offset = 0;
            dbis[0].range = in_bytes;
            dbis[1].buffer = out_buf;
            dbis[1].offset = 0;
            dbis[1].range = out_bytes;

            VkWriteDescriptorSet writes[2]{};
            writes[0].sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;
            writes[0].dstSet = dset;
            writes[0].dstBinding = 0;
            writes[0].descriptorCount = 1;
            writes[0].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
            writes[0].pBufferInfo = &dbis[0];
            writes[1].sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET;
            writes[1].dstSet = dset;
            writes[1].dstBinding = 1;
            writes[1].descriptorCount = 1;
            writes[1].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
            writes[1].pBufferInfo = &dbis[1];
            vkUpdateDescriptorSets(device, 2, writes, 0, nullptr);
        }

        {
            VkCommandBufferAllocateInfo cbai{};
            cbai.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO;
            cbai.commandPool = cmd_pool;
            cbai.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY;
            cbai.commandBufferCount = 1;
            if (vkAllocateCommandBuffers(device, &cbai, &cmd) != VK_SUCCESS) {
                rc = -25;
                goto cleanup;
            }
        }

        {
            VkCommandBufferBeginInfo cbbi{};
            cbbi.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO;
            cbbi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
            vkBeginCommandBuffer(cmd, &cbbi);
            vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipeline);
            vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipe_layout, 0, 1, &dset, 0, nullptr);
            PushParams pc{count};
            vkCmdPushConstants(cmd, pipe_layout, VK_SHADER_STAGE_COMPUTE_BIT, 0, sizeof(pc), &pc);
            vkCmdDispatch(cmd, 1, 1, 1);
            vkEndCommandBuffer(cmd);
        }

        {
            VkFenceCreateInfo fci{};
            fci.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO;
            if (vkCreateFence(device, &fci, nullptr, &fence) != VK_SUCCESS) {
                rc = -26;
                goto cleanup;
            }
            VkSubmitInfo si{};
            si.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO;
            si.commandBufferCount = 1;
            si.pCommandBuffers = &cmd;
            VkResult sres = vkQueueSubmit(queue, 1, &si, fence);
            last_vk_res = sres;
            if (sres != VK_SUCCESS) {
                if (sres == VK_ERROR_DEVICE_LOST) {
                    device_lost = true;
                    ready = false;
                }
                rc = -27;
                goto cleanup;
            }
            VkResult wr = vkWaitForFences(device, 1, &fence, VK_TRUE, 2000000000ULL);
            last_vk_res = wr;
            if (wr != VK_SUCCESS) {
                if (wr == VK_ERROR_DEVICE_LOST) {
                    device_lost = true;
                    ready = false;
                }
                rc = -28;
                goto cleanup;
            }
        }

        {
            void* mapped_out = nullptr;
            if (vkMapMemory(device, out_mem, 0, out_bytes, 0, &mapped_out) != VK_SUCCESS) {
                rc = -29;
                goto cleanup;
            }
            const float* res = reinterpret_cast<const float*>(mapped_out);
            *out_h = res[0];
            *out_v = res[1];
            vkUnmapMemory(device, out_mem);
        }

    cleanup:
        if (fence != VK_NULL_HANDLE) vkDestroyFence(device, fence, nullptr);
        if (cmd != VK_NULL_HANDLE) vkFreeCommandBuffers(device, cmd_pool, 1, &cmd);
        if (dset != VK_NULL_HANDLE) vkFreeDescriptorSets(device, desc_pool, 1, &dset);
        if (out_mem != VK_NULL_HANDLE) vkFreeMemory(device, out_mem, nullptr);
        if (out_buf != VK_NULL_HANDLE) vkDestroyBuffer(device, out_buf, nullptr);
        if (in_mem != VK_NULL_HANDLE) vkFreeMemory(device, in_mem, nullptr);
        if (in_buf != VK_NULL_HANDLE) vkDestroyBuffer(device, in_buf, nullptr);
        return rc;
    }

    ~VulkanComputeSession() {
        if (device != VK_NULL_HANDLE && !device_lost) {
            vkDeviceWaitIdle(device);
            if (cmd_pool != VK_NULL_HANDLE) vkDestroyCommandPool(device, cmd_pool, nullptr);
            if (desc_pool != VK_NULL_HANDLE) vkDestroyDescriptorPool(device, desc_pool, nullptr);
            if (pipeline != VK_NULL_HANDLE) vkDestroyPipeline(device, pipeline, nullptr);
            if (shader_mod != VK_NULL_HANDLE) vkDestroyShaderModule(device, shader_mod, nullptr);
            if (pipe_layout != VK_NULL_HANDLE) vkDestroyPipelineLayout(device, pipe_layout, nullptr);
            if (desc_layout != VK_NULL_HANDLE) vkDestroyDescriptorSetLayout(device, desc_layout, nullptr);
            vkDestroyDevice(device, nullptr);
        }
        if (instance != VK_NULL_HANDLE && !device_lost) vkDestroyInstance(instance, nullptr);
    }
};

static VulkanComputeSession g_session;

extern "C" {
__declspec(dllexport) int vulkan_init_varentropy(const uint8_t* spv_bytes, uint32_t spv_len, char* out_name, int max_name_len) {
    int rc = g_session.init(spv_bytes, spv_len);
    if (rc == 0 && out_name && max_name_len > 0) {
        std::snprintf(out_name, static_cast<size_t>(max_name_len), "%s", g_session.device_name);
    }
    return rc;
}

__declspec(dllexport) int vulkan_dispatch_varentropy(const float* logits, uint32_t count, float* out_h, float* out_v) {
    return g_session.dispatch_varentropy(logits, count, out_h, out_v);
}

__declspec(dllexport) int vulkan_last_vk_result() {
    return static_cast<int>(g_session.last_vk_res);
}
}
