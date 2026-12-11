# SPDX-License-Identifier: GPL-2.0-only
#
# dae 数据面运行时（DaeStudio 配套）：官方 v2.1.3 arm64 发行包 = 内核 + geoip/geosite
# 上游：https://github.com/daeuniverse/dae/releases/tag/v2.1.3

include $(TOPDIR)/rules.mk

PKG_NAME:=daestudio-runtime
PKG_VERSION:=2.1.3
PKG_RELEASE:=1

PKG_SOURCE:=dae-linux-arm64.zip
PKG_SOURCE_URL:=https://github.com/daeuniverse/dae/releases/download/v$(PKG_VERSION)
PKG_HASH:=b2c2bf2508d4fe07c43cc80ec6c73ea47cb5acf5ab93175c45320e09d2e1073c
PKG_BUILD_DIR:=$(BUILD_DIR)/$(PKG_NAME)-$(PKG_VERSION)
PKG_UNPACK:=unzip -o -q $(DL_DIR)/$(PKG_SOURCE) -d $(PKG_BUILD_DIR)

PKG_LICENSE:=MIT
PKG_MAINTAINER:=daeuniverse

include $(INCLUDE_DIR)/package.mk

define Package/daestudio-runtime
  SECTION:=net
  CATEGORY:=Network
  SUBMENU:=Web Servers/Proxies
  TITLE:=dae core runtime for DaeStudio (v$(PKG_VERSION), arm64)
  URL:=https://github.com/daeuniverse/dae
  DEPENDS:=@aarch64
endef

define Package/daestudio-runtime/description
 dae 数据面内核与分流数据库（geoip.dat / geosite.dat），取自 daeuniverse 官方
 v2.1.3 的 dae-linux-arm64.zip。CO-RE 依赖内核 BTF（本固件已开）。随包提供
 /etc/init.d/dae 守护脚本：配置由 DaeStudio 面板写入 /etc/dae/config.dae，
 缺配置或内核无 BTF 时脚本静默不启动。
endef

define Package/daestudio-runtime/conffiles
/etc/config/dae
endef

define Build/Compile
	:
endef

define Package/daestudio-runtime/install
	$(INSTALL_DIR) $(1)/usr/bin $(1)/usr/share/dae
	$(INSTALL_DIR) $(1)/etc/init.d $(1)/etc/config
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/dae-linux-arm64 $(1)/usr/bin/dae
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/geoip.dat $(1)/usr/share/dae/geoip.dat
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/geosite.dat $(1)/usr/share/dae/geosite.dat
	$(INSTALL_BIN) ./files/dae.init $(1)/etc/init.d/dae
	$(INSTALL_CONF) ./files/dae.config $(1)/etc/config/dae
endef

$(eval $(call BuildPackage,daestudio-runtime))
