/* Vulkan 1.0, no surface. Verify the first enumerated device executes a render
 * pass and stores a nonzero color visible to the CPU. Process-local tests. */
#include <vulkan/vulkan.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#define CHECK(x) do { VkResult res_=(x); if(res_) {fprintf(stderr,"%s -> %d\n",#x,res_);return 2;} } while (0)
static uint32_t type(VkPhysicalDevice p,VkMemoryRequirements r,VkMemoryPropertyFlags flags) {
    VkPhysicalDeviceMemoryProperties props;
    vkGetPhysicalDeviceMemoryProperties(p,&props);
    for(uint32_t i=0;i<props.memoryTypeCount;i++)
        if((r.memoryTypeBits&(1u<<i)) && (props.memoryTypes[i].propertyFlags&flags)==flags) return i;
    return UINT32_MAX;
}
int main(int argc,char **argv) {
    setvbuf(stdout,NULL,_IOLBF,0);
    if(argc>1 && !strcmp(argv[1],"stock") && !dlopen("libwayland-client.so.0",RTLD_LOCAL|RTLD_NOW))return 10;
    VkInstance inst;
    VkInstanceCreateInfo ici={.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    CHECK(vkCreateInstance(&ici,NULL,&inst));
    uint32_t n=16;
    VkPhysicalDevice devs[16];
    CHECK(vkEnumeratePhysicalDevices(inst,&n,devs));
    if(!n)return 3;
    for(unsigned i=0;i<n;i++){
        VkPhysicalDeviceProperties pp;
        vkGetPhysicalDeviceProperties(devs[i],&pp);
        printf("device %u %s\n",i,pp.deviceName);
    }
    VkPhysicalDevice gpu=devs[0];
    VkQueueFamilyProperties families[32];
    uint32_t nf=32,q=0;
    vkGetPhysicalDeviceQueueFamilyProperties(gpu,&nf,families);
    while(q<nf && !(families[q].queueFlags&VK_QUEUE_GRAPHICS_BIT)) q++;
    if(q==nf) return 4;
    float prio=1.0f;
    VkDeviceQueueCreateInfo qi={.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,.queueFamilyIndex=q,.queueCount=1,.pQueuePriorities=&prio};
    VkDeviceCreateInfo di={.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,.queueCreateInfoCount=1,.pQueueCreateInfos=&qi};
    VkDevice d;
    CHECK(vkCreateDevice(gpu,&di,NULL,&d));
    VkQueue queue;
    vkGetDeviceQueue(d,q,0,&queue);
    const VkFormat format=VK_FORMAT_R8G8B8A8_UNORM;
    VkImageCreateInfo imageInfo={.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,.imageType=VK_IMAGE_TYPE_2D,.extent={32,32,1},.mipLevels=1,.arrayLayers=1,.samples=VK_SAMPLE_COUNT_1_BIT,.format=format,
        .usage=VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT|VK_IMAGE_USAGE_TRANSFER_SRC_BIT,.tiling=VK_IMAGE_TILING_OPTIMAL};
    VkImage img;
    CHECK(vkCreateImage(d,&imageInfo,NULL,&img));
    VkMemoryRequirements req;
    vkGetImageMemoryRequirements(d,img,&req);
    VkMemoryAllocateInfo ai={.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,.allocationSize=req.size,.memoryTypeIndex=type(gpu,req,0)};
    if(ai.memoryTypeIndex==UINT32_MAX)return 5;
    VkDeviceMemory imem,bmem;
    CHECK(vkAllocateMemory(d,&ai,NULL,&imem));
    CHECK(vkBindImageMemory(d,img,imem,0));
    VkImageViewCreateInfo vi={.sType=VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,.image=img,.viewType=VK_IMAGE_VIEW_TYPE_2D,.format=format,.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1}};
    VkImageView view;
    CHECK(vkCreateImageView(d,&vi,NULL,&view));
    VkBufferCreateInfo bi={.sType=VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,.size=4096,.usage=VK_BUFFER_USAGE_TRANSFER_DST_BIT};
    VkBuffer buf;
    CHECK(vkCreateBuffer(d,&bi,NULL,&buf));
    vkGetBufferMemoryRequirements(d,buf,&req);
    ai.allocationSize=req.size;
    ai.memoryTypeIndex=type(gpu,req,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT);
    if(ai.memoryTypeIndex==UINT32_MAX)return 6;
    CHECK(vkAllocateMemory(d,&ai,NULL,&bmem));
    CHECK(vkBindBufferMemory(d,buf,bmem,0));
    VkAttachmentDescription att={.format=format,.samples=VK_SAMPLE_COUNT_1_BIT,.loadOp=VK_ATTACHMENT_LOAD_OP_CLEAR,.storeOp=VK_ATTACHMENT_STORE_OP_STORE,.stencilLoadOp=VK_ATTACHMENT_LOAD_OP_DONT_CARE,.stencilStoreOp=VK_ATTACHMENT_STORE_OP_DONT_CARE,.initialLayout=VK_IMAGE_LAYOUT_UNDEFINED,.finalLayout=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL};
    VkAttachmentReference ref={0,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
    VkSubpassDescription sub={.pipelineBindPoint=VK_PIPELINE_BIND_POINT_GRAPHICS,.colorAttachmentCount=1,.pColorAttachments=&ref};
    VkSubpassDependency dep={0,VK_SUBPASS_EXTERNAL,VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT,VK_ACCESS_TRANSFER_READ_BIT,0};
    VkRenderPassCreateInfo ri={.sType=VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,.attachmentCount=1,.pAttachments=&att,.subpassCount=1,.pSubpasses=&sub,.dependencyCount=1,.pDependencies=&dep};
    VkRenderPass render;
    CHECK(vkCreateRenderPass(d,&ri,NULL,&render));
    VkFramebufferCreateInfo fi={.sType=VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,.renderPass=render,.attachmentCount=1,.pAttachments=&view,.width=32,.height=32,.layers=1};
    VkFramebuffer fb;
    CHECK(vkCreateFramebuffer(d,&fi,NULL,&fb));
    VkCommandPoolCreateInfo pi={.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,.queueFamilyIndex=q};
    VkCommandPool pool;
    CHECK(vkCreateCommandPool(d,&pi,NULL,&pool));
    VkCommandBufferAllocateInfo ci={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,.commandPool=pool,.commandBufferCount=1,.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY};
    VkCommandBuffer cmd;
    CHECK(vkAllocateCommandBuffers(d,&ci,&cmd));
    VkCommandBufferBeginInfo begin={.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    CHECK(vkBeginCommandBuffer(cmd,&begin));
    VkClearValue color={.color.float32={1,0,1,1}};
    VkRenderPassBeginInfo rbi={.sType=VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,.renderPass=render,.framebuffer=fb,.renderArea={{0,0},{32,32}},.clearValueCount=1,.pClearValues=&color};
    vkCmdBeginRenderPass(cmd,&rbi,VK_SUBPASS_CONTENTS_INLINE);
    vkCmdEndRenderPass(cmd);
    VkBufferImageCopy copy={.imageSubresource={VK_IMAGE_ASPECT_COLOR_BIT,0,0,1},.imageExtent={32,32,1}};
    vkCmdCopyImageToBuffer(cmd,img,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,buf,1,&copy);
    VkMemoryBarrier barrier={.sType=VK_STRUCTURE_TYPE_MEMORY_BARRIER,.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT,.dstAccessMask=VK_ACCESS_HOST_READ_BIT};
    vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&barrier,0,NULL,0,NULL);
    CHECK(vkEndCommandBuffer(cmd));
    VkSubmitInfo si={.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO,.commandBufferCount=1,.pCommandBuffers=&cmd};
    CHECK(vkQueueSubmit(queue,1,&si,VK_NULL_HANDLE));
    CHECK(vkQueueWaitIdle(queue));
    void *mapped;
    CHECK(vkMapMemory(d,bmem,0,VK_WHOLE_SIZE,0,&mapped));
    VkMappedMemoryRange range={.sType=VK_STRUCTURE_TYPE_MAPPED_MEMORY_RANGE,.memory=bmem,.size=VK_WHOLE_SIZE};
    CHECK(vkInvalidateMappedMemoryRanges(d,1,&range));
    unsigned good=0;
    for(unsigned i=0;i<1024;i++) if(!memcmp((const unsigned char*)mapped+4*i,"\xff\x00\xff\xff",4)) good++;
    printf("device 0 graphics queue %u, magenta pixels %u/1024\n",q,good);
    vkUnmapMemory(d,bmem);
    vkDestroyCommandPool(d,pool,NULL); vkDestroyFramebuffer(d,fb,NULL);
    vkDestroyRenderPass(d,render,NULL); vkDestroyImageView(d,view,NULL);
    vkDestroyImage(d,img,NULL); vkDestroyBuffer(d,buf,NULL);
    vkFreeMemory(d,imem,NULL); vkFreeMemory(d,bmem,NULL);
    vkDestroyDevice(d,NULL); vkDestroyInstance(inst,NULL);
    return good==1024?0:7;
}
