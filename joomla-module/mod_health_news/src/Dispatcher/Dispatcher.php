<?php
/**
 * File: joomla-module/mod_health_news/src/Dispatcher/Dispatcher.php
 * @version 1.0.0
 */

declare(strict_types=1);

namespace INatural\Module\HealthNews\Site\Dispatcher;

defined('_JEXEC') or die;

use Joomla\CMS\Dispatcher\AbstractModuleDispatcher;

class Dispatcher extends AbstractModuleDispatcher
{
    public const VERSION = '1.0.0';

    /**
     * @return array<string, mixed>
     */
    protected function getLayoutData(): array
    {
        $data = parent::getLayoutData();
        $data['moduleVersion'] = self::VERSION;

        return $data;
    }
}
