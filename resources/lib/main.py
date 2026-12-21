# -*- coding: utf-8 -*-
"""
The main addon module

SPDX-License-Identifier: MIT

"""
from ckfw import utils as pyUtils
from ckfw import kodiUi as KodiUI
from ckfw.kodi import Kodi
from .db import DB
from .ardAudiothekGql import ArdAudiothekGql
#
class Main(Kodi):
    """
    The plugin: main menu, lists from the local index (organizations, channels, broadcasts, tags),
    episodes, livestreams, search and download
    """

    # localized texts (strings.po)
    TEXT_CLEAR_CACHE = 30015
    TEXT_CACHE_CLEARED = 30016
    TEXT_CACHE_NOT_CLEARED = 30017

    def __init__(self):
        """ Opens the index database """
        super(Main, self).__init__()
        self.logger = self.createLogger('Main')
        self.db = DB(self, pyUtils.createPath((self.getAddonDataPath(), 'audiothekDB.db')))
        self.refresh = ArdAudiothekGql(self, self.db)
        #

    def run(self):
        """ Handles one plugin call (parameter mode; missing or unknown: main menu) and closes the database """
        #
        mode = self.getParameters('mode')
        parameterId = self.getParameters('id')
        self.logger.info('Run Plugin with Parameters {}', self.getParameters())
        if mode == 'clearCache':
            self.clearCache()
            return
        if mode == 'refresh':
            # menu action (no folder): delete the index, the refreshed menu loads it again
            self.clearCache()
            self.executebuiltin('Container.Refresh')
            return
        if mode != self.DOWNLOAD_MODE:
            # the index is refreshed if it is older than the update interval (not needed for a download)
            self.refresh.run()
        if mode == 'organization':
            mmUI = KodiUI.KodiUI(self, 'movies', [KodiUI.KodiUI.SORT_TITLE])
            self.genList(mmUI, self.db.getOrganizations(), 'channel')
            #
        elif mode == 'channel':
            mmUI = KodiUI.KodiUI(self, 'movies', [KodiUI.KodiUI.SORT_TITLE])
            self.genList(mmUI, self.db.getChannel(parameterId),'broadcast')
            #
        elif mode == 'broadcast':
            mmUI = KodiUI.KodiUI(self, 'movies', [KodiUI.KodiUI.SORT_TITLE])
            self.genList(mmUI, self.db.getBroadcast(parameterId),'episode')
            #
        elif mode == 'episode':
            self.refresh.loadEpisode(parameterId)
            mmUI = KodiUI.KodiUI(self, 'audio')
            self.genItems(mmUI, self.db.getEpisodes(parameterId))
            #            
        elif mode == 'tags':
            mmUI = KodiUI.KodiUI(self, 'movies', [KodiUI.KodiUI.SORT_TITLE])
            self.genList(mmUI, self.db.getTags(parameterId), 'tag')
            #
        elif mode == 'tag':
            mmUI = KodiUI.KodiUI(self, 'movies', [KodiUI.KodiUI.SORT_TITLE])
            self.genList(mmUI, self.db.getTag(parameterId), 'episode')
            #
        elif mode == 'livestream':
            mmUI = KodiUI.KodiUI(self, 'movies', [KodiUI.KodiUI.SORT_TITLE])
            self.genLivestream(mmUI, self.db.getLivestream())
            #
        elif mode == 'search':
            pQuery = self.get_entered_text()
            if pQuery and pQuery[1]:
                cmd = 'Container.refresh({})'.format(self.generateUrl({'mode': "searchQuery",'queryString': pQuery[0]}))
                self.logger.debug('cmd {}',cmd)
                self.endOfDirectory()
                self.executebuiltin(cmd)
            #
        elif mode == 'searchQuery':
            # the sort methods of the episodes: with title only Kodi 20 showed no duration
            mmUI = KodiUI.KodiUI(self, 'audio')
            query = self.getParameters('queryString')
            if query:
                self.genSeachItems(mmUI, self.refresh.query(query))
            #
        elif mode == self.DOWNLOAD_MODE:
            self.runDownload()
            #
        else:
            mmUI = KodiUI.KodiUI(self, '', [KodiUI.KodiUI.SORT_TITLE])
            self.getMainMenuData(mmUI)
        #
        self.db.exit()

    def clearCache(self):
        """
        Deletes the local index (button in the settings); the next call loads it again.
        If the file cannot be deleted (e.g. locked), the index stays valid and an error is shown.
        """
        if not self.db.reset():
            self.logger.error('cache not cleared')
            self.showNotification(self.TEXT_CACHE_NOT_CLEARED, self.TEXT_CLEAR_CACHE)
            return
        self.setLastUpdateIndex('0')
        self.showNotification(self.TEXT_CACHE_CLEARED, self.TEXT_CLEAR_CACHE)

    ##########
    
    
        # General
    def getIconSize(self):
        """ Setting: image width for the {width} placeholder of image urls """
        return self.getSetting('iconSize')

    def getIconRatio(self):
        """ Setting: image ratio for the {ratio} placeholder of image urls """
        return self.getSetting('iconRatio')

    def getLastUpdateIndex(self):
        """ Setting: time of the last index update in epoch seconds, 0 if missing or invalid """
        try:
            return int(self.getSetting('lastUpdateIndex'))
        except Exception:
            return 0

    def setLastUpdateIndex(self, pValue):
        """
        Stores the time of the last index update

        Args:
            pValue(str): epoch seconds
        """
        self.setSetting('lastUpdateIndex', pValue)

    def getUpdateInterval(self):
        """
        Setting: update interval of index and episodes in minutes

        Raises:
            ValueError: the setting is no number
        """
        return int(self.getSetting('updateInterval'))

    #############

    # main menu: (text id, mode, icon in resources/icons)
    # menu entries that run an action instead of opening a folder
    ACTION_MODES = ('refresh',)

    MAIN_MENU = (
        (30001, 'organization', 'icon-org.png'),
        (30002, 'channel', 'icon-channel.png'),
        (30003, 'broadcast', 'icon-broadcast.png'),
        (30005, 'livestream', 'icon-livestream.png'),
        (30010, 'tags', 'icon-tags.png'),
        (30011, 'search', 'icon-search.png'),
        (30006, 'refresh', 'icon-refresh.png'),
    )

    def getMainMenuData(self, pUI):
        """
        Shows the main menu (MAIN_MENU)

        Args:
            pUI(KodiUI): the list to fill and render
        """
        for textId, mode, icon in self.MAIN_MENU:
            if mode in self.ACTION_MODES:
                pUI.addListItem(pTitle=self.localizeString(textId), pUrl=self.generateUrl({'mode': mode}),
                                pIcon=self.getIconPath(icon), pPlayable=False)
            else:
                pUI.addDirectoryItem(pTitle=self.localizeString(textId), pUrl=self.generateUrl({'mode': mode}),
                                     pIcon=self.getIconPath(icon))
        #
        pUI.render()

    def _image(self, pUrl):
        """ Image url with the placeholders {ratio} and {width} of the settings, None without url """
        if not pUrl:
            return None
        return pUrl.replace('{ratio}', self.getIconRatio()).replace('{width}', self.getIconSize())

    ############
    #
    # specific transformations
    #
    ###########
    
    # id, name, imgage
    def genList(self, pUI, pData, pTargetMode):
        """
        Shows folders

        Args:
            pUI(KodiUI): the list to fill and render

            pData(list): rows (id, name, image url)

            pTargetMode(str): mode of the plugin call that opens a folder
        """
        for element in pData:
            icon = self._image(element[2])
            #
            targetUrl = self.generateUrl({
                'mode': pTargetMode,
                'id' : element[0]
                })
            pUI.addDirectoryItem(pTitle=element[1], pUrl=targetUrl, pIcon=icon)
        #
        pUI.render()
        #
        self.setViewId(self.resolveViewId('THUMBNAIL'))
        #

    #episodeId, episodeTitle, episodeDuration, episodeAired, episodeDescription, episodeUrl, episodeImage, created
    def genItems(self, pUI, pData):
        """
        Shows episodes with a context menu entry for the download

        Args:
            pUI(KodiUI): the list to fill and render

            pData(list): rows (episodeId, title, duration, aired, description, url, image url, created)
        """
        for element in pData:
            icon = self._image(element[6])
            #
            cm = self.downloadContextMenu(element[1], element[5])
            #
            pUI.addListItem(
                pTitle=element[1], 
                pUrl=element[5], 
                pPlot=element[4],
                pDuration=element[2],
                pAired=element[3],
                pIcon=icon,
                pContextMenu=cm
            )
        #
        pUI.render()
        #

    #livestreamId, livestreamName, livestreamImage, livestreamUrl, livestreamDescription
    def genLivestream(self, pUI, pData):
        """
        Shows the livestreams

        Args:
            pUI(KodiUI): the list to fill and render

            pData(list): rows (id, name, image url, url, description)
        """
        for element in pData:
            icon = self._image(element[2])
            #
            pUI.addListItem(
                pTitle=element[1], 
                pUrl=element[3], 
                pIcon=icon
            )
        #
        pUI.render()
        #
        self.setViewId(self.resolveViewId('THUMBNAIL'))
        #

    # id, title, image, url, duration, publishDate, synopsis
    def genSeachItems(self, pUI, pData):
        """
        Shows the search result: broadcasts as folders, episodes with a context menu entry for the download

        Args:
            pUI(KodiUI): the list to fill and render

            pData(list): rows of ArdAudiothekGql.query
        """
        for element in pData:
            icon = self._image(element[2])
            #
            if len(element) > 3:
                cm = self.downloadContextMenu(element[1], element[3])
                #
                pUI.addListItem(
                    pTitle=element[1], 
                    pUrl=element[3], 
                    pPlot=element[6],
                    pDuration=element[4],
                    pAired=element[5],
                    pIcon=icon,
                    pContextMenu=cm
                )
            else:
                targetUrl = self.generateUrl({
                    'mode': 'episode',
                    'id' : element[0]
                })
                pUI.addDirectoryItem(pTitle=element[1], pUrl=targetUrl, pIcon=icon)
        #
        pUI.render()
        #