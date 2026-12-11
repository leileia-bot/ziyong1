# SPDX-License-Identifier: GPL-2.0-only
#
# DaeStudio (daed-next) —— dae 的可视化控制面板，源码编译
# 上游：https://github.com/skylink9119/DaeStudio（v2.0.9，纯标准库，无第三方 Go 依赖）

include $(TOPDIR)/rules.mk

PKG_NAME:=daed-next
PKG_VERSION:=2.0.9
PKG_RELEASE:=1

PKG_SOURCE:=DaeStudio-$(PKG_VERSION).tar.gz
PKG_SOURCE_URL:=https://codeload.github.com/skylink9119/DaeStudio/tar.gz/refs/tags/v$(PKG_VERSION)?
PKG_HASH:=0223e83d60f65396801869819f28fea7aeccba24e2d5ed119a429f8363a7e904
PKG_BUILD_DIR:=$(BUILD_DIR)/DaeStudio-$(PKG_VERSION)

PKG_LICENSE:=GPL-3.0-only
PKG_LICENSE_FILES:=LICENSE
PKG_MAINTAINER:=skylink9119

PKG_BUILD_DEPENDS:=golang/host
PKG_BUILD_PARALLEL:=1
PKG_BUILD_FLAGS:=no-mips16

GO_PKG:=daed-next
GO_PKG_BUILD_PKG:=daed-next/cmd/daed-next
GO_PKG_LDFLAGS:=-s -w -buildid=
GO_PKG_LDFLAGS_X:= \
	daed-next/internal/daemon.PanelVersion=v$(PKG_VERSION) \
	daed-next/internal/daemon.DefaultUpdateRepo=skylink9119/DaeStudio

include $(INCLUDE_DIR)/package.mk
include $(TOPDIR)/feeds/packages/lang/golang/golang-package.mk

# 上游 go.mod 带 toolchain go1.27.4，OpenWrt 的 golang 未必有这一版；
# 代码只用到 go1.24 的语言特性（crypto/pbkdf2 等），去掉 toolchain 行让本地工具链直编。
define Build/Prepare
	$(call Build/Prepare/Default)
	sed -i '/^toolchain /d' $(PKG_BUILD_DIR)/go.mod
endef

define Build/Compile
	$(call GoPackage/Build/Compile)
endef

define Package/daed-next
  SECTION:=net
  CATEGORY:=Network
  SUBMENU:=Web Servers/Proxies
  TITLE:=DaeStudio (daed-next) control panel for dae
  URL:=https://github.com/skylink9119/DaeStudio
  DEPENDS:=+ca-bundle +kmod-tun +kmod-veth +kmod-sched-core +kmod-sched-bpf \
	+kmod-nft-tproxy +@KERNEL_XDP_SOCKETS
endef

define Package/daed-next/description
 DaeStudio 是 dae 的独立全栈面板（订阅、节点、策略组、分流规则、配置快照），
 监听 :2023，通过 procd 托管。/usr/bin/dae 内核不随本包提供：由面板首次启动时
 自动下载补齐，或另行安装 daestudio-runtime。
endef

define Package/daed-next/conffiles
/etc/config/daestudio
endef

define Package/daed-next/install
	$(call GoPackage/Package/Install/Bin,$(1))
	$(INSTALL_DIR) $(1)/etc/init.d $(1)/etc/config
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/deploy/openwrt/daed-next.init $(1)/etc/init.d/daed-next
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/deploy/openwrt/daestudio.init $(1)/etc/init.d/daestudio
	$(INSTALL_CONF) $(PKG_BUILD_DIR)/deploy/openwrt/daestudio.config $(1)/etc/config/daestudio
endef

define Package/luci-app-daed-next
  SECTION:=luci
  CATEGORY:=LuCI
  SUBMENU:=3. Applications
  TITLE:=LuCI support for DaeStudio (daed-next)
  URL:=https://github.com/skylink9119/DaeStudio
  PKGARCH:=all
  DEPENDS:=+daed-next
endef

define Package/luci-app-daed-next/description
 在「服务 → DaeStudio 面板」里嵌入 daed-next 的 Web UI（iframe 指向 :2023），
 并注册 ubus 对象 luci.daestudio 供 OpenClash 配置导入使用。
endef

define Package/luci-app-daed-next/install
	$(INSTALL_DIR) $(1)/usr/libexec/rpcd
	$(INSTALL_DIR) $(1)/usr/share/luci/menu.d
	$(INSTALL_DIR) $(1)/usr/share/rpcd/acl.d
	$(INSTALL_DIR) $(1)/www/luci-static/resources/view/daed-next
	$(INSTALL_DIR) $(1)/www/luci-static/resources/daestudio
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/deploy/openwrt/luci.daestudio $(1)/usr/libexec/rpcd/luci.daestudio
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/deploy/openwrt/luci/menu.json $(1)/usr/share/luci/menu.d/luci-app-daestudio.json
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/deploy/openwrt/luci/acl.json $(1)/usr/share/rpcd/acl.d/luci-app-daed-next.json
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/deploy/openwrt/luci/view.js $(1)/www/luci-static/resources/view/daed-next/main-4bbf7676.js
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/htdocs/luci-static/resources/daestudio/clash_converter.js $(1)/www/luci-static/resources/daestudio/clash_converter.js
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/htdocs/luci-static/resources/daestudio/yaml.mjs $(1)/www/luci-static/resources/daestudio/yaml.mjs
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/htdocs/luci-static/resources/daestudio/YAML-LICENSE $(1)/www/luci-static/resources/daestudio/YAML-LICENSE
endef

define Package/luci-app-daed-next/postinst
#!/bin/sh
[ -n "$${IPKG_INSTROOT}" ] || {
	rm -f /tmp/luci-indexcache*
	rm -rf /tmp/luci-modulecache/*
	/etc/init.d/rpcd restart >/dev/null 2>&1 || /etc/init.d/rpcd reload >/dev/null 2>&1 || true
}
endef

$(eval $(call BuildPackage,daed-next))
$(eval $(call BuildPackage,luci-app-daed-next))
